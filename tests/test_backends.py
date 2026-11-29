from types import SimpleNamespace

import pytest
from PIL import Image

from vlmdoc.backends import AnthropicBackend, FakeBackend, MLXBackend, image_block, make_backend
from vlmdoc.config import ModelRef, RunConfig

IMAGE = Image.new("RGB", (40, 60), "white")
CONFIG = RunConfig("outputs/runs", 1000, 50, {"tiny": ModelRef("org/Tiny-4bit", "0" * 40)})


def chunk(text, **extra):
    return SimpleNamespace(text=text, **extra)


def fake_loader(repo, revision):
    def generate(prompt, image, max_tokens):
        assert prompt == "<img>read" and image.size == (40, 60) and max_tokens == 50
        yield chunk('{"total": ')
        yield chunk(
            "1}", prompt_tokens=900, generation_tokens=7, finish_reason="stop", peak_memory=2.5
        )

    return lambda prompt: "<img>" + prompt, generate


def test_mlx_joins_the_stream_and_reads_the_counts():
    backend = MLXBackend("org/Tiny-4bit", "0" * 40, 50, loader=fake_loader)
    result = backend.extract(IMAGE, "read")
    assert result.text == '{"total": 1}'
    assert (result.input_tokens, result.output_tokens) == (900, 7)
    assert result.stop_reason == "end_turn" and result.peak_memory_gb == 2.5
    assert 0 <= result.ttft_s <= result.latency_s
    assert backend.name == "mlx:Tiny-4bit"


def test_mlx_reports_a_cut_off_reply():
    def loader(repo, revision):
        return str, lambda *a: iter([chunk("{", finish_reason="length")])

    backend = MLXBackend("org/Tiny", loader=loader)
    assert backend.extract(IMAGE, "read").stop_reason == "max_tokens"


class Client:
    def __init__(self, stop_reason="end_turn", model="claude-opus-5-5"):
        self.calls = []
        self.response = SimpleNamespace(
            stop_reason=stop_reason,
            model=model,
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text='{"total": 2}'),
            ],
            usage=SimpleNamespace(input_tokens=2000, output_tokens=100),
        )
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def test_claude_request_and_cost():
    client = Client()
    result = AnthropicBackend(client=client).extract(IMAGE, "read")
    request = client.calls[0]
    assert request["model"] == "claude-opus-5-5"
    assert request["fallbacks"] == "default"
    assert request["output_config"] == {"effort": "low"}
    assert [part["type"] for part in request["messages"][0]["content"]] == ["image", "text"]
    assert "temperature" not in request and "thinking" not in request
    assert result.text == '{"total": 2}'
    assert result.cost_usd == pytest.approx((2000 * 4 + 100 * 20) / 1e6)


def test_claude_refusal_gives_an_empty_reply():
    result = AnthropicBackend(client=Client("refusal")).extract(IMAGE, "read")
    assert result.text == "" and result.stop_reason == "refusal"


def test_image_block_is_base64_jpeg():
    source = image_block(IMAGE)["source"]
    assert source["media_type"] == "image/jpeg" and source["data"].startswith("/9j/")


def test_fake_backend_cycles():
    backend = FakeBackend(["a", "b"])
    assert [backend.extract(IMAGE, "p").text for _ in range(3)] == ["a", "b", "a"]


def test_make_backend():
    assert make_backend("fake", CONFIG).name == "fake"
    with pytest.raises(ValueError, match="unknown local model"):
        make_backend("mlx:huge", CONFIG)
    with pytest.raises(ValueError, match="unknown backend"):
        make_backend("gpu", CONFIG)
