"""Tests for the opt-in AI assist in agent_03 (mocked gateway, fake data only)."""
from app.agents.agent_03 import tools
from app.agents.agent_03.llm import generate_ai_assist, redact_text
from app.agents.agent_03.schemas import AI_ADVISORY_NOTICE, Agent03Input



class FakeClient:
    def __init__(self, response=None, configured=True):
        self._response = response
        self._configured = configured
        self.calls = []

    def is_configured(self):
        return self._configured

    def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self._response


def _assist(client, message="The product arrived broken.", name=None):
    return generate_ai_assist(
        subject="Broken item",
        message=message,
        category="product_quality",
        priority="medium",
        language="en",
        customer_name=name,
        client=client,
    )


def test_redact_text_masks_contact_details_and_name():
    text = "Call me on +20 100 123 4567 or ali@example.com, Ahmed Hassan"
    out = redact_text(text, customer_name="Ahmed Hassan")
    assert "ali@example.com" not in out
    assert "123 4567" not in out
    assert "Ahmed" not in out
    assert "[EMAIL]" in out and "[PHONE]" in out and "[NAME]" in out


def test_not_configured_returns_status_without_calling_chat():
    client = FakeClient(configured=False)
    result = _assist(client)
    assert result["llm_status"] == "not_configured"
    assert result["ai_summary"] is None
    assert client.calls == []


def test_success_returns_summary_reply_and_notice():
    client = FakeClient(
        {
            "status": "success",
            "content": '{"summary": "Item arrived broken.", "draft_reply": "We are sorry to hear that."}',
        }
    )
    result = _assist(client)
    assert result["llm_status"] == "used"
    assert result["ai_summary"] == "Item arrived broken."
    assert result["ai_draft_reply"] == "We are sorry to hear that."
    assert result["ai_advisory_notice"] == AI_ADVISORY_NOTICE


def test_personal_data_is_not_sent_to_gateway():
    client = FakeClient(
        {"status": "success", "content": '{"summary": "s", "draft_reply": "r"}'}
    )
    _assist(client, message="Contact ali@example.com or 01001234567", name="Ahmed")
    sent = " ".join(m["content"] for m in client.calls[0])
    assert "ali@example.com" not in sent
    assert "01001234567" not in sent


def test_model_output_is_redacted_too():
    client = FakeClient(
        {
            "status": "success",
            "content": '{"summary": "Write to bob@example.com", "draft_reply": "Call 01001234567"}',
        }
    )
    result = _assist(client)
    assert "bob@example.com" not in result["ai_summary"]
    assert "01001234567" not in result["ai_draft_reply"]


def test_invalid_json_returns_invalid_output():
    client = FakeClient({"status": "success", "content": "not json at all"})
    result = _assist(client)
    assert result["llm_status"] == "invalid_output"
    assert result["ai_summary"] is None


def test_missing_keys_returns_invalid_output():
    client = FakeClient({"status": "success", "content": '{"summary": "only this"}'})
    assert _assist(client)["llm_status"] == "invalid_output"


def test_gateway_failures_map_to_status():
    for status in ("timeout", "rate_limited", "unavailable"):
        client = FakeClient({"status": status, "content": None})
        assert _assist(client)["llm_status"] == status
    client = FakeClient({"status": "weird", "content": None})
    assert _assist(client)["llm_status"] == "error"


def test_exception_never_breaks_triage():
    class Boom(FakeClient):
        def chat(self, messages, **kwargs):
            raise RuntimeError("boom")

    assert _assist(Boom())["llm_status"] == "error"
    from app.agents.agent_03 import tools
from app.agents.agent_03.schemas import Agent03Input


def _complaint(use_llm):
    return Agent03Input(
        action="submit",
        subject="Broken item",
        message="The product arrived broken and I want a replacement.",
        use_llm=use_llm,
    )


def test_submit_without_llm_never_calls_gateway(monkeypatch):
    def boom(**kwargs):
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr(tools, "generate_ai_assist", boom)
    result = tools.submit_complaint(_complaint(False))
    assert result["llm_status"] == "not_used"
    assert result["ai_summary"] is None


def test_submit_with_llm_adds_fields_without_changing_triage(monkeypatch):
    baseline = tools.submit_complaint(_complaint(False))

    monkeypatch.setattr(
        tools,
        "generate_ai_assist",
        lambda **kwargs: {
            "llm_status": "used",
            "ai_summary": "Item arrived broken.",
            "ai_draft_reply": "We are sorry.",
            "ai_advisory_notice": AI_ADVISORY_NOTICE,
        },
    )
    result = tools.submit_complaint(_complaint(True))
    assert result["llm_status"] == "used"
    assert result["ai_summary"] == "Item arrived broken."
    assert result["category"] == baseline["category"]
    assert result["priority"] == baseline["priority"]
    assert result["department"] == baseline["department"]