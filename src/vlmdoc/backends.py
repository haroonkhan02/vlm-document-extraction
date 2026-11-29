"""Vision-language backends behind one call: ``extract(image, prompt) -> Completion``.

- ``MLXBackend``: an open-weight model on Apple silicon through ``mlx-vlm``, decoded
  greedily so a run repeats.
- ``AnthropicBackend``: Claude through the Anthropic SDK. The client can be injected,
  so tests never use the network. A live run needs an Anthropic API key.
- ``FakeBackend``: scripted replies for tests.
"""

from __future__ import annotations

import base64
import io
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Protocol

from PIL import Image

from vlmdoc.config import RunConfig

# USD per million tokens (input, output), Anthropic list prices
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
JPEG_QUALITY = 95


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0  # request start to last token
    ttft_s: float = 0.0  # request start to first token
    stop_reason: str = "end_turn"
    cost_usd: float = 0.0
    peak_memory_gb: float = 0.0

    def as_dict(self) -> dict:
        return asdict(self)


class Backend(Protocol):
    name: str

    def extract(self, image: Image.Image, prompt: str) -> Completion: ...


class FakeBackend:
    """Returns scripted replies: a list used in turn, or a function of the prompt."""

    def __init__(self, replies: Sequence[str] | Callable[[str], str], name: str = "fake"):
        self.name = name
        self._replies = replies
        self.calls: list[tuple[tuple[int, int], str]] = []

    def extract(self, image: Image.Image, prompt: str) -> Completion:
        self.calls.append((image.size, prompt))
        if callable(self._replies):
            text = self._replies(prompt)
        else:
            text = self._replies[(len(self.calls) - 1) % len(self._replies)]
        return Completion(text=text, model=self.name)


def _load_mlx(repo: str, revision: str | None):
    try:
        import mlx_vlm
        from huggingface_hub import snapshot_download
        from mlx_vlm.prompt_utils import apply_chat_template
        from mlx_vlm.utils import load_config as model_config
    except ImportError as error:
        raise SystemExit('local models need mlx-vlm: pip install -e ".[mlx]"') from error
    path = snapshot_download(repo, revision=revision)
    model, processor = mlx_vlm.load(path)
    config = model_config(path)

    def render(prompt: str) -> str:
        return apply_chat_template(processor, config, prompt, num_images=1)

    def generate(prompt: str, image: Image.Image, max_tokens: int):
        return mlx_vlm.stream_generate(
            model, processor, prompt, image=[image], max_tokens=max_tokens, temperature=0.0
        )

    return render, generate


class MLXBackend:
    """``loader`` returns (render, generate); tests pass fakes."""

    def __init__(
        self,
        repo: str,
        revision: str | None = None,
        max_tokens: int = 1500,
        loader: Callable = _load_mlx,
    ):
        self._render, self._generate = loader(repo, revision)
        self.repo = repo
        self.max_tokens = max_tokens
        self.name = f"mlx:{repo.split('/')[-1]}"

    def extract(self, image: Image.Image, prompt: str) -> Completion:
        rendered = self._render(prompt)
        start = time.perf_counter()
        first, parts, last = 0.0, [], None
        for last in self._generate(rendered, image, self.max_tokens):
            if not parts:
                first = time.perf_counter() - start
            parts.append(last.text)
        latency = time.perf_counter() - start
        finish = getattr(last, "finish_reason", None)
        return Completion(
            text="".join(parts),
            model=self.repo,
            input_tokens=int(getattr(last, "prompt_tokens", 0) or 0),
            output_tokens=int(getattr(last, "generation_tokens", 0) or 0),
            latency_s=latency,
            ttft_s=first,
            stop_reason="max_tokens" if finish == "length" else "end_turn",
            peak_memory_gb=float(getattr(last, "peak_memory", 0.0) or 0.0),
        )


def image_block(image: Image.Image) -> dict:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
    data = base64.standard_b64encode(buffer.getvalue()).decode("ascii")
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": data},
    }


class AnthropicBackend:
    """Claude with the image before the instructions.

    Thinking stays adaptive and its depth is set by ``effort``. Server-side refusal
    fallbacks are on; if a refusal survives them the reply is empty, which scores as
    no JSON. The answer is asked for in the prompt, not forced by a schema, so schema
    validity is measured the same way as for the local models.
    """

    def __init__(
        self,
        model: str = "claude-opus-5-5",
        effort: str = "low",
        max_tokens: int = 8000,
        client=None,
    ):
        if client is None:
            try:
                import anthropic
            except ImportError as error:
                raise SystemExit('Claude needs the SDK: pip install -e ".[claude]"') from error
            client = anthropic.Anthropic()
        self.client = client
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.name = f"anthropic:{model}:{effort}"

    def extract(self, image: Image.Image, prompt: str) -> Completion:
        start = time.perf_counter()
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[
                {"role": "user", "content": [image_block(image), {"type": "text", "text": prompt}]}
            ],
            output_config={"effort": self.effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        latency = time.perf_counter() - start
        stop = response.stop_reason or "end_turn"
        text = ""
        if stop != "refusal":
            text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        served = getattr(response, "model", None) or self.model
        usage = response.usage
        price_in, price_out = PRICES.get(served, PRICES.get(self.model, (0.0, 0.0)))
        cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1e6
        return Completion(
            text=text,
            model=served,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            latency_s=latency,
            ttft_s=latency,
            stop_reason=stop,
            cost_usd=cost,
        )


def make_backend(spec: str, config: RunConfig) -> Backend:
    """``mlx:<name in the config>``, ``anthropic[:model[:effort]]`` or ``fake``."""
    kind, _, rest = spec.partition(":")
    if kind == "mlx":
        if rest not in config.models:
            raise ValueError(f"unknown local model {rest!r}; the config has {list(config.models)}")
        ref = config.models[rest]
        return MLXBackend(ref.repo, ref.revision, config.max_tokens)
    if kind == "anthropic":
        model, _, effort = rest.partition(":")
        return AnthropicBackend(model or "claude-opus-5-5", effort or "low")
    if kind == "fake":
        return FakeBackend(['{"line_items": []}'])
    raise ValueError(f"unknown backend {spec!r}")
