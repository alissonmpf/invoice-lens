import json

import anthropic
import httpx2
import pytest

from invoice_lens import classify
from invoice_lens.categories import Category, by_ncm

PRODUCTS = [("TONER PRETO", "84439933"), ("CAFE\n500G", "09012100")]


def claude(handler) -> anthropic.Anthropic:
    """The real SDK with the network replaced, so the request it builds is checked too."""
    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))
    return anthropic.Anthropic(api_key="test", max_retries=0, http_client=http)


def message(text: str, stop_reason: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": classify.MODEL,
        "content": [{"type": "text", "text": text}] if text else [], "stop_reason": stop_reason,
        "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    })  # fmt: skip


def test_sends_only_descriptions_and_codes_and_reads_the_categories():
    sent = {}

    def answer(request):
        sent.update(json.loads(request.content))
        items = [{"id": 0, "category": "Office supplies"}, {"id": 1, "category": "Food and pantry"},
                 {"id": 9, "category": "Other"}]  # fmt: skip
        return message(json.dumps({"items": items}))

    found = classify.classify(claude(answer), PRODUCTS)
    assert found == {PRODUCTS[0]: Category.OFFICE, PRODUCTS[1]: Category.FOOD}
    assert sent["messages"][0]["content"] == "0\t84439933\tTONER PRETO\n1\t09012100\tCAFE 500G"
    assert sent["output_config"]["effort"] == "low"
    assert set(Category) <= set(str(sent["output_config"]["format"]).split("'"))


@pytest.mark.parametrize(
    ("response", "text"),
    [
        (httpx2.Response(401, json={}), "rejected the credentials"),
        (httpx2.Response(429, json={}), "limit was reached"),
        (httpx2.Response(500, json={}), "returned an error"),
        (message("", "refusal"), "incomplete answer"),
        (message('{"items": [', "max_tokens"), "incomplete answer"),
        (message('{"items": []}', "schema_enforcement_failed"), "incomplete answer"),
    ],
)
def test_reports_a_failed_answer(response, text):
    with pytest.raises(classify.ClassifierError, match=text):
        classify.classify(claude(lambda request: response), PRODUCTS)


def test_reports_an_unreachable_api():
    def fail(request):
        raise httpx2.ConnectError("no network")

    with pytest.raises(classify.ClassifierError, match="could not be reached"):
        classify.classify(claude(fail), PRODUCTS)


def test_the_rule_prefers_the_longest_code():
    assert by_ncm("48025610") == Category.OFFICE
    assert by_ncm("48191000") == Category.PACKAGING
    assert by_ncm("99999999") == by_ncm("") == Category.OTHER
