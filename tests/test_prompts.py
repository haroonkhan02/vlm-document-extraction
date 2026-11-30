import pytest

from vlmdoc.prompts import CHOSEN, TASKS, prompt_sha, prompt_text, styles_for
from vlmdoc.schema import ITEM_FIELDS, RECEIPT_FIELDS, SCALAR_FIELDS, parse_reply

PROMPTS = [(task, style) for task in TASKS for style in styles_for(task)]


@pytest.mark.parametrize(("task", "style"), PROMPTS)
def test_prompts_name_every_key(task, style):
    fields = SCALAR_FIELDS if task == "invoice" else RECEIPT_FIELDS
    text = prompt_text(task, style)
    for name in [*fields, *ITEM_FIELDS, "line_items"]:
        assert name in text, name


def test_fingerprints_differ_between_prompts():
    assert len({prompt_sha(t, s) for t, s in PROMPTS}) == len(PROMPTS) == 8


def test_roles_prompt_extends_the_chosen_invoice_rules():
    assert prompt_text("invoice", "roles").startswith(prompt_text("invoice", "rules"))
    assert prompt_text("invoice", "slots").startswith(prompt_text("invoice", "roles"))
    assert styles_for("receipt") == ("basic", "rules", "examples")


def test_unknown_prompt():
    with pytest.raises(ValueError, match="unknown prompt"):
        prompt_text("invoice", "long")


def test_receipt_replies_have_their_own_schema():
    reply = '{"line_items": [{"description": "Es teh", "quantity": 2, "unit_price": null, '
    reply += '"amount": 10000}], "subtotal": null, "tax_amount": null, "total": 10000}'
    assert parse_reply(reply, "receipt").schema_valid
    assert not parse_reply(reply, "invoice").schema_valid
    as_text = reply.replace("10000}", '"10.000"}')
    assert not parse_reply(as_text, "receipt").schema_valid


def test_a_prompt_is_chosen_for_every_task():
    assert set(CHOSEN) == set(TASKS)
    assert all(style in styles_for(task) for task, style in CHOSEN.items())
