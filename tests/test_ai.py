from __future__ import annotations

import json
import urllib.error

from backend import ai, config


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def sample_payload():
    return {
        "title_zh": "核心接口联调延后",
        "title_en": "Core API integration delayed",
        "description_zh": "支付接口有字段未确认，可能压缩 UAT 窗口。",
        "description_en": "Two payment API fields remain unconfirmed.",
        "category": "technical",
        "owner": "陈默",
        "status": "open",
        "likelihood": 4,
        "impact": 5,
        "mitigation_zh": "冻结接口契约。",
        "mitigation_en": "Freeze the API contract.",
    }


def test_claude_messages_tool_call(monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-ant-test-key")
    monkeypatch.setattr(config, "CLAUDE_MODEL", "claude-sonnet-test")
    captured: dict = {}

    tool_input = {
        "category": "technical",
        "suggested_impact": 5,
        "suggested_likelihood": 4,
        "confidence": 0.88,
        "title_en": "Core API integration delayed",
        "description_en": "Payment API fields remain unconfirmed, compressing UAT.",
        "suggestion_zh": "冻结接口契约，每日由架构组裁决未决字段，并保留旧通道回滚开关。",
        "suggestion_en": "Freeze the API contract, resolve fields daily in the architecture group, and keep a legacy rollback switch.",
        "summary_zh": "接口延后属于高影响技术风险。",
        "summary_en": "The integration delay is a high-impact technical risk.",
        "rationale_zh": "影响大且发生概率高。",
        "rationale_en": "High consequence and high likelihood.",
    }

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse({
            "content": [{
                "type": "tool_use",
                "name": "submit_risk_analysis",
                "input": tool_input,
            }],
            "stop_reason": "tool_use",
        })

    monkeypatch.setattr(ai.urllib.request, "urlopen", fake_urlopen)
    result = ai.analyse(sample_payload())

    assert result["engine"] == "claude"
    assert result["model"] == "claude-sonnet-test"
    assert result["score"] == 20
    assert result["priority"] == "P1"
    assert result["confidence"] == 0.88
    assert result["suggestion_zh"].startswith("冻结接口契约")

    request = captured["request"]
    assert request.full_url.endswith("/v1/messages")
    assert request.get_header("X-api-key") == "sk-ant-test-key"
    assert request.get_header("Anthropic-version") == "2023-06-01"
    body = captured["body"]
    assert body["model"] == "claude-sonnet-test"
    assert body["tool_choice"] == {"type": "tool", "name": "submit_risk_analysis"}
    assert body["tools"][0]["input_schema"]["properties"]["category"]["enum"]
    assert "project risk analyst" in body["system"].lower()


def test_remote_failure_falls_back_to_local(monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-ant-test-key")

    def fail(*args, **kwargs):
        raise urllib.error.URLError("network unavailable")

    monkeypatch.setattr(ai.urllib.request, "urlopen", fail)
    result = ai.analyse(sample_payload())
    assert result["engine"] == "local"
    assert "Claude" in result["fallback_reason"]
    assert result["suggestion_en"]
    assert result["priority"] in {"P1", "P2", "P3", "P4"}


def test_no_key_uses_local_fallback(monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "")
    result = ai.analyse(sample_payload())
    assert result["engine"] == "local"
    assert "ANTHROPIC_API_KEY" in result["fallback_reason"]