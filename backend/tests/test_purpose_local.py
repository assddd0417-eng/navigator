"""사업 목적 부합(#16) 내부 AI 판단: Ollama 가짜 응답, 시간 초과, localhost 외 주소 거부, 의미 비교 대체."""
import json

import httpx
import pytest

from app.config import get_settings
from app.services import fit, purpose_local

SEM = {"similarity": 0.42, "level": "PARTIAL", "label": "보통"}
LINES = ["주요 사업: 전술통신 부품 제조", "주요 제품: 군 무전기 RF 모듈 - 전술 무전기용", "인증: 국방품질경영체제"]


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "purpose_judge_mode", "local")
    monkeypatch.setattr(s, "ollama_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(s, "ollama_model", "qwen2.5:7b")
    monkeypatch.setattr(s, "ollama_timeout_s", 60.0)
    return s


def _ollama(monkeypatch, handler):
    """purpose_local 이 만드는 httpx.AsyncClient 를 가짜 Ollama 로 바꾼다. 부른 요청을 돌려준다."""
    seen = []
    real = httpx.AsyncClient

    def factory(*a, **kw):
        def h(req):
            seen.append(req)
            return handler(req)
        kw["transport"] = httpx.MockTransport(h)
        return real(*a, **kw)

    monkeypatch.setattr(purpose_local.httpx, "AsyncClient", factory)
    return seen


def _reply(obj) -> httpx.Response:
    return httpx.Response(200, json={"message": {"role": "assistant", "content": json.dumps(obj, ensure_ascii=False)}})


async def _no_company(conn, org_id):
    return {"main_business": "전술통신 부품 제조", "products": ["군 무전기 RF 모듈 - 전술 무전기용"],
            "technologies": [], "certifications": ["국방품질경영체제"]}


@pytest.mark.parametrize("url,ok", [
    ("http://127.0.0.1:11434", True), ("http://localhost:11434", True), ("http://[::1]:11434", True),
    ("http://192.168.0.10:11434", False), ("https://api.example.com", False), ("http://localhost.evil.com", False),
    ("ftp://127.0.0.1", False), ("", False)])
def test_is_local_url(url, ok):
    assert purpose_local.is_local_url(url) is ok


def test_parse_keeps_only_real_company_basis():
    out = purpose_local.parse(json.dumps({"level": "full", "reason": "전술통신 부품 국산화 목적과 직접 관련됨",
                                         "company_basis": ["주요 사업: 전술통신 부품 제조", "지어낸 실적 100억"]}), LINES)
    assert out["level"] == "FULL" and out["label"] == "높음"
    assert out["company_basis"] == ["주요 사업: 전술통신 부품 제조"]


@pytest.mark.parametrize("text", ["not json", "[]", json.dumps({"level": "MAYBE", "reason": "x"}),
                                  json.dumps({"level": "LOW"})])
def test_parse_rejects_bad_format(text):
    with pytest.raises(purpose_local.LocalAiError):
        purpose_local.parse(text, LINES)


async def test_local_ai_judges_with_purpose_and_company(monkeypatch, settings):
    seen = _ollama(monkeypatch, lambda req: _reply(
        {"level": "FULL", "reason": "부품 국산화 목적과 주요 제품이 직접 관련됨",
         "company_basis": ["주요 제품: 군 무전기 RF 모듈 - 전술 무전기용"]}))
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, None, {7: SEM}, {7: "수입 부품의 국산화로 공급망 안정"})
    p = out[7]
    assert p["method"] == "LOCAL_AI" and p["level"] == "FULL" and p["model"] == "qwen2.5:7b"
    assert p["purpose_text"] == "수입 부품의 국산화로 공급망 안정"
    assert p["company_basis"] == ["주요 제품: 군 무전기 RF 모듈 - 전술 무전기용"]
    assert p["similarity"] == 0.42                       # 의미 비교 값은 함께 남김
    body = json.loads(seen[0].content)
    assert str(seen[0].url) == "http://127.0.0.1:11434/api/chat" and body["model"] == "qwen2.5:7b"
    assert "수입 부품의 국산화" in body["messages"][0]["content"] and "상담 내용 없음" in body["messages"][0]["content"]


async def test_timeout_falls_back_to_semantic_and_stops(monkeypatch, settings):
    def slow(req):
        raise httpx.ReadTimeout("timeout", request=req)
    seen = _ollama(monkeypatch, slow)
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, "수출 확대", {1: SEM, 2: SEM}, {1: "목적 A", 2: "목적 B"})
    assert len(seen) == 1                                # 시간 초과 뒤에는 더 부르지 않음
    for aid in (1, 2):
        assert out[aid]["method"] == "SEMANTIC" and out[aid]["level"] == "PARTIAL"
        assert "60초" in out[aid]["fallback"] and "의미 비교로 대체" in out[aid]["fallback"]


async def test_ollama_down_falls_back(monkeypatch, settings):
    def down(req):
        raise httpx.ConnectError("refused", request=req)
    _ollama(monkeypatch, down)
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, None, {1: SEM}, {1: "목적"})
    assert out[1]["method"] == "SEMANTIC" and "Ollama 연결 실패" in out[1]["fallback"]


async def test_bad_reply_falls_back_only_that_announcement(monkeypatch, settings):
    replies = iter([httpx.Response(200, json={"message": {"content": "형식 없는 답"}}),
                    _reply({"level": "LOW", "reason": "관련 낮음", "company_basis": []})])
    seen = _ollama(monkeypatch, lambda req: next(replies))
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, None, {1: SEM, 2: SEM}, {1: "목적 A", 2: "목적 B"})
    assert len(seen) == 2
    assert out[1]["method"] == "SEMANTIC" and out[2]["method"] == "LOCAL_AI" and out[2]["level"] == "LOW"


async def test_non_localhost_url_is_never_called(monkeypatch, settings):
    monkeypatch.setattr(settings, "ollama_url", "https://api.example.com")
    seen = _ollama(monkeypatch, lambda req: _reply({"level": "FULL", "reason": "x"}))
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, None, {1: SEM}, {1: "목적"})
    assert seen == []
    assert out[1]["method"] == "SEMANTIC" and "localhost 외 주소" in out[1]["fallback"]


def test_fit_shows_local_ai_basis():
    items = [{"id": 1, "name": "사업 목적 부합", "points": 20, "kind": "PURPOSE", "areas": []}]
    purpose = {"similarity": 0.4, "level": "FULL", "label": "높음", "reason": "직접 관련됨", "method": "LOCAL_AI",
               "model": "qwen2.5:7b", "purpose_text": "부품 국산화", "company_basis": ["주요 사업: 부품"],
               "elapsed_ms": 1200}
    row = fit.evaluate(items, {}, purpose, [])["items"][0]
    assert row["level"] == "FULL" and row["basis"].startswith("내부 AI(qwen2.5:7b) 판단 높음")
    assert row["purpose_judge"]["purpose_text"] == "부품 국산화"
    sem = fit.evaluate(items, {}, {**SEM, "method": "SEMANTIC", "fallback": "내부 AI 판단 불가(x), 의미 비교로 대체함"},
                       [])["items"][0]
    assert sem["level"] == "PARTIAL" and "의미 비교로 대체함" in sem["basis"]


async def test_missing_model_falls_back_and_stops(monkeypatch, settings):
    seen = _ollama(monkeypatch, lambda req: httpx.Response(404, json={"error": "model not found"}))
    monkeypatch.setattr(purpose_local, "company_info", _no_company)
    out = await purpose_local.apply(None, 101, None, {1: SEM, 2: SEM}, {1: "목적 A", 2: "목적 B"})
    assert len(seen) == 1
    assert all(out[a]["method"] == "SEMANTIC" and "모델 qwen2.5:7b 없음" in out[a]["fallback"] for a in (1, 2))