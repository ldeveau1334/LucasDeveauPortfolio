"""API, AI step, explanations and edge cases. The AI itself is replaced by a local stand-in."""

import json
import logging
import re
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from conftest import SITUATIONS, run
from fastapi.testclient import TestClient

from brainscope import api, extract
from brainscope.explain import NEAR_BASELINE, build_result, describe, why
from brainscope.features import FEATURE_NAMES, Features, ai_schema
from brainscope.regions import REGIONS

REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
client = TestClient(api.app, raise_server_exceptions=False)


def answer(**changes):
    return json.dumps({**Features().model_dump(), **changes})


class FakeAI:
    """Stands in for the SDK client: gives each reply in turn and records the calls."""

    def __init__(self, monkeypatch, *replies, stop_reason="end_turn"):
        self.replies, self.calls, self.stop_reason = list(replies), [], stop_reason
        monkeypatch.setattr(
            extract.anthropic, "Anthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=self.create))
        )

    def create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        blocks = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=reply)]
        return SimpleNamespace(stop_reason=self.stop_reason, content=blocks)


@pytest.fixture(autouse=True)
def empty_cache():
    api.feature_cache.clear()


def post(**body):
    return client.post("/api/simulate", json=body)


def status_error(kind, status):
    return kind("secret detail", response=httpx.Response(status, request=REQUEST), body=None)


def test_examples_run_without_the_ai(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("examples must not use the AI")

    monkeypatch.setattr(api, "extract", forbidden)
    examples = client.get("/api/examples").json()
    assert len(examples) >= 4
    for example in examples:
        result = post(example_id=example["id"])
        assert result.status_code == 200
        body = result.json()
        assert len(body["activity"]) == len(body["connection_signals"]) == 400
        assert len(body["regions"]) == 43
    assert post(example_id="nope").status_code == 404


def test_regions_endpoint():
    body = client.get("/api/regions").json()
    assert [r["id"] for r in body["regions"]] == list(REGIONS)
    assert all(r["name"] and r["job"] and r["sources"][0]["url"].startswith("https://") for r in body["regions"])
    result = post(example_id="snake").json()
    assert len(result["connection_signals"][0]) == 2 * len(body["connections"])


def test_custom_prompt_uses_the_configured_model_and_schema_once(monkeypatch):
    ai = FakeAI(monkeypatch, answer(movement=0.8, music=0.9))
    first = post(prompt="  Playing Guitar ")
    assert first.status_code == 200
    assert post(prompt="playing guitar").json() == first.json()
    assert len(ai.calls) == 1
    call = ai.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert call["output_config"]["format"]["schema"] == ai_schema()
    assert "Playing Guitar" in call["messages"][0]["content"]


def test_schema_asks_for_features_only():
    schema = ai_schema()
    assert set(schema["properties"]) == set(FEATURE_NAMES) | {"body_side", "state", "status"}
    assert not set(schema["properties"]) & set(REGIONS)
    text = json.dumps(schema) + extract.SYSTEM
    for region in REGIONS.values():
        assert region.id not in text


@pytest.mark.parametrize(
    "body", [{"prompt": ""}, {"prompt": "  \n"}, {"prompt": "a" * 501}, {}, {"prompt": "a", "example_id": "snake"}, {"prompt": 3}]
)
def test_bad_requests(body, monkeypatch):
    ai = FakeAI(monkeypatch)
    result = post(**body)
    assert result.status_code == 422
    assert set(result.json()["error"]) == {"code", "message", "retryable"}
    assert not ai.calls


def test_unknown_addresses_use_the_error_format():
    assert client.get("/nope").json()["error"]["code"] == "not_found"
    assert client.get("/api/simulate").json()["error"]["code"] == "http_error"


def test_500_characters_after_trimming_is_allowed(monkeypatch):
    FakeAI(monkeypatch, answer(sound=1))
    assert post(prompt=" " + "a" * 500 + " ").status_code == 200


@pytest.mark.parametrize("status,phrase", [("unclear", "riding a bike"), ("self_harm", "988")])
def test_situations_that_are_not_simulated(status, phrase, monkeypatch):
    FakeAI(monkeypatch, answer(status=status))
    monkeypatch.setattr(api, "simulate", lambda *_: pytest.fail("must not simulate"))
    error = post(prompt="something").json()["error"]
    assert error["code"] == status and phrase in error["message"]
    if status == "self_harm":
        assert "findahelpline.com" in error["message"] and "emergency" in error["message"]


@pytest.mark.parametrize(
    "failure,code,retryable",
    [
        (anthropic.APITimeoutError(REQUEST), "ai_timeout", True),
        (anthropic.APIConnectionError(request=REQUEST), "ai_unavailable", True),
        (status_error(anthropic.RateLimitError, 429), "ai_unavailable", True),
        (status_error(anthropic.InternalServerError, 529), "ai_unavailable", True),
        (status_error(anthropic.AuthenticationError, 401), "ai_not_configured", False),
        (status_error(anthropic.BadRequestError, 400), "ai_not_configured", False),
        (TypeError("Could not resolve authentication method"), "ai_not_configured", False),
    ],
)
def test_ai_failures(failure, code, retryable, monkeypatch):
    ai = FakeAI(monkeypatch, failure)
    error = post(prompt="something").json()["error"]
    assert (error["code"], error["retryable"]) == (code, retryable)
    assert "secret" not in error["message"]
    assert len(ai.calls) == 1


BAD = ["not json", "[]", answer(pain=2), answer(amygdala=1), json.dumps({"pain": 1}), ""]


@pytest.mark.parametrize("bad", BAD)
def test_invalid_answer_is_retried_once(bad, monkeypatch):
    ai = FakeAI(monkeypatch, bad, answer(pain=1))
    assert post(prompt="ouch").status_code == 200
    assert len(ai.calls) == 2
    api.feature_cache.clear()
    ai = FakeAI(monkeypatch, bad, bad, answer(pain=1))
    assert post(prompt="ouch").json()["error"]["code"] == "ai_invalid"
    assert len(ai.calls) == 2


def test_refusal_is_not_retried(monkeypatch):
    ai = FakeAI(monkeypatch, "", answer(), stop_reason="refusal")
    assert post(prompt="something").json()["error"]["code"] == "ai_refused"
    assert len(ai.calls) == 1


def test_missing_credential_with_the_real_sdk(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert post(prompt="something").json()["error"]["code"] == "ai_not_configured"
    assert post(example_id="snake").status_code == 200


def test_unexpected_errors_stay_in_the_error_format(monkeypatch):
    monkeypatch.setattr(api, "simulate", lambda *_: 1 / 0)
    result = post(example_id="snake")
    assert result.status_code == 500 and result.json()["error"]["retryable"]


def test_prompts_are_not_logged(monkeypatch, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    FakeAI(monkeypatch, answer(sound=1), status_error(anthropic.BadRequestError, 400))
    post(prompt="zebra xylophone")
    post(prompt="zebra trombone")
    out = capfd.readouterr()
    assert "zebra" not in caplog.text + out.out + out.err


def sentences(text):
    return len(re.findall(r"[.!?](?:\s|$)", text))


@pytest.mark.parametrize("key", SITUATIONS)
def test_explanations_match_the_run(key):
    result = build_result(run(key))
    assert 2 <= sentences(result["summary"]) <= 5
    scores = [abs(r["score"]) for r in result["regions"]]
    assert scores == sorted(scores, reverse=True)
    for region in result["regions"]:
        effects = [abs(item["effect"]) for item in region["inputs"]]
        assert effects == sorted(effects, reverse=True)
        if abs(region["score"]) < NEAR_BASELINE:
            assert "resting level" in region["why"]
            continue
        same = [i for i in region["inputs"] if (i["effect"] > 0) == (region["score"] > 0)]
        assert same, region["id"]
        assert describe(same[:1]).rstrip(")") in region["why"]


def test_inputs_that_cancel_out_are_not_called_weak():
    inputs = [
        {"kind": "region", "id": "hypothalamus", "channel": "rem", "effect": -0.28},
        {"kind": "region", "id": "hippocampus", "channel": "recall", "effect": 0.2},
    ]
    text = why("posterior_cingulate_cortex", 0.001, inputs)
    assert "cancelled out" in text and "weak" not in text
    assert "the hippocampus" in text and "the hypothalamus" in text


def test_resting_quietly_says_so():
    assert "near baseline" in build_result(run("rest"))["summary"]
