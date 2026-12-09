"""사업 목적 부합(#16) 내부 AI 판단. PURPOSE_JUDGE_MODE=local 일 때만 쓴다 (기본은 의미 비교).

- 이 PC 의 Ollama(OLLAMA_URL, 기본 http://127.0.0.1:11434)만 부른다. localhost·127.0.0.1·::1 이 아닌 주소는 부르지 않는다
- 외부 AI API 키를 쓰지 않는다. 공고 목적 문장과 기업 정보(주요 사업·제품·보유 기술·인증)·상담 내용만 보낸다
- 공고 한 건에 한 번 부르고, 응답 제한은 OLLAMA_TIMEOUT_S(기본 60초)
- 실패·꺼짐·시간 초과·응답 형식 오류면 의미 비교 결과를 그대로 쓰고 대체 사유를 남긴다
- 결과는 상담 참고자료이며 최종 판정은 담당자가 확정한다. 진단 점수·자격 판정 규칙과는 무관하다
"""
from __future__ import annotations

import json
import logging
import time
from urllib.parse import urlsplit

import httpx
from psycopg import AsyncConnection

from app.config import get_settings

log = logging.getLogger(__name__)

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
LEVEL_KO = {"FULL": "높음", "PARTIAL": "보통", "LOW": "낮음"}
MAX_ITEMS = 8          # 기업 정보 항목별 최대 개수 (프롬프트 길이 제한)

PROMPT = """너는 국방 지원사업 상담을 돕는 검토자다. 아래 공고의 사업 목적과 기업 정보를 비교해
기업이 이 사업 목적에 얼마나 부합하는지 판단하라. 주어진 정보만 근거로 삼고 추측하지 마라.

[공고 사업 목적]
{purpose}

[기업 정보]
{company}

[상담 내용]
{concern}

다음 JSON 하나만 출력하라.
{{"level": "FULL" | "PARTIAL" | "LOW", "reason": "판단 이유 한두 문장(명사형 종결, ~함/~됨)",
 "company_basis": ["판단에 쓴 기업 정보 항목을 위 목록에서 그대로 옮겨 적기"]}}
FULL = 사업 목적과 직접 관련, PARTIAL = 일부 관련, LOW = 관련 낮음."""


class LocalAiError(Exception):
    def __init__(self, msg: str, fatal: bool = False):
        super().__init__(msg)
        self.fatal = fatal   # 연결 실패·시간 초과: 나머지 공고도 같은 결과라 더 부르지 않음


def is_local_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and (parts.hostname or "") in LOCAL_HOSTS


async def company_info(conn: AsyncConnection, org_id: int) -> dict:
    """기업 정보 근거: 주요 사업, 주요 제품, 보유 기술, 인증."""
    p = await (await conn.execute(
        "SELECT main_business FROM ax.company_profile WHERE organization_id = %s", (org_id,))).fetchone()
    products = [r["t"] for r in await (await conn.execute(
        """SELECT concat_ws(' - ', name, description) AS t FROM ax.company_product
            WHERE organization_id = %s ORDER BY id LIMIT %s""", (org_id, MAX_ITEMS))).fetchall()]
    techs = [r["t"] for r in await (await conn.execute(
        """SELECT concat_ws(' - ', tech_name, description) AS t FROM ax.company_technology
            WHERE organization_id = %s ORDER BY id LIMIT %s""", (org_id, MAX_ITEMS))).fetchall()]
    certs = [r["t"] for r in await (await conn.execute(
        """SELECT t.name_ko AS t FROM ax.company_certification c
             JOIN ax.code_certification_type t ON t.code = c.cert_type_code
            WHERE c.organization_id = %s AND (c.expires_on IS NULL OR c.expires_on >= current_date)
            ORDER BY c.id LIMIT %s""", (org_id, MAX_ITEMS))).fetchall()]
    return {"main_business": (p or {}).get("main_business"), "products": products, "technologies": techs,
            "certifications": certs}


def company_lines(info: dict) -> list[str]:
    lines = []
    if info.get("main_business"):
        lines.append(f"주요 사업: {info['main_business']}")
    lines += [f"주요 제품: {x}" for x in info.get("products", [])]
    lines += [f"보유 기술: {x}" for x in info.get("technologies", [])]
    lines += [f"인증: {x}" for x in info.get("certifications", [])]
    return lines


def parse(text: str, allowed_basis: list[str]) -> dict:
    """Ollama 응답(JSON 문자열)을 검사한다. 형식이 맞지 않으면 LocalAiError."""
    try:
        d = json.loads(text)
    except (TypeError, json.JSONDecodeError) as e:
        raise LocalAiError("응답이 JSON 이 아님") from e
    if not isinstance(d, dict):
        raise LocalAiError("응답 형식 오류")
    level = str(d.get("level", "")).strip().upper()
    reason = d.get("reason")
    if level not in LEVEL_KO or not isinstance(reason, str) or not reason.strip():
        raise LocalAiError("응답에 level·reason 없음")
    basis = d.get("company_basis") or []
    if not isinstance(basis, list):
        basis = [basis]
    # 기업 정보 목록에 실제로 있는 항목만 근거로 인정하고, 목록의 원래 문장으로 표시 (지어낸 근거 차단)
    kept: list[str] = []
    for b in (str(x).strip() for x in basis):
        line = next((a for a in allowed_basis if b and (b in a or a in b)), None)
        if line and line not in kept:
            kept.append(line)
    return {"level": level, "label": LEVEL_KO[level], "reason": reason.strip()[:400], "company_basis": kept}


async def call_ollama(purpose_text: str, lines: list[str], concern: str | None) -> dict:
    s = get_settings()
    if not is_local_url(s.ollama_url):
        raise LocalAiError("localhost 외 주소는 쓰지 않음", fatal=True)
    prompt = PROMPT.format(purpose=purpose_text, company="\n".join(f"- {x}" for x in lines) or "- (없음)",
                           concern=(concern or "").strip() or "(상담 내용 없음)")
    body = {"model": s.ollama_model, "stream": False, "format": "json",
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "num_predict": 300}}
    url = s.ollama_url.rstrip("/") + "/api/chat"
    try:
        async with httpx.AsyncClient(timeout=s.ollama_timeout_s, trust_env=False) as client:
            r = await client.post(url, json=body)
    except httpx.TimeoutException as e:
        raise LocalAiError(f"응답 제한 {s.ollama_timeout_s:.0f}초 초과", fatal=True) from e
    except httpx.HTTPError as e:
        raise LocalAiError("Ollama 연결 실패", fatal=True) from e
    if r.status_code != 200:
        # 404 = 모델 없음: 나머지 공고도 같은 결과라 더 부르지 않음
        raise LocalAiError(f"Ollama 응답 {r.status_code}" + (f", 모델 {s.ollama_model} 없음" if r.status_code == 404 else ""),
                           fatal=r.status_code == 404)
    try:
        content = r.json()["message"]["content"]
    except (ValueError, KeyError, TypeError) as e:
        raise LocalAiError("응답 형식 오류") from e
    return parse(content, lines)


async def apply(conn: AsyncConnection, org_id: int, concern: str | None, purpose: dict[int, dict],
                purpose_texts: dict[int, str | None]) -> dict[int, dict]:
    """의미 비교 결과(purpose)를 내부 AI 판단으로 바꾼다. purpose_texts: 판단할 공고의 목적 문장.
    판단하지 못한 공고는 의미 비교 결과를 그대로 두고 대체 사유를 붙인다."""
    s = get_settings()
    out = dict(purpose)
    targets = [aid for aid, t in purpose_texts.items() if aid in purpose and t and t.strip()]
    if not targets:
        return out
    lines = company_lines(await company_info(conn, org_id))
    stop: str | None = None if is_local_url(s.ollama_url) else "localhost 외 주소는 쓰지 않음"
    for aid in targets:
        sem = purpose[aid]
        base = {**sem, "purpose_text": purpose_texts[aid], "company_basis": [], "model": s.ollama_model}
        if stop is None:
            t0 = time.monotonic()
            try:
                j = await call_ollama(purpose_texts[aid], lines, concern)
                out[aid] = {**base, **j, "method": "LOCAL_AI", "elapsed_ms": round((time.monotonic() - t0) * 1000)}
                continue
            except LocalAiError as e:
                log.warning("내부 AI 사업 목적 판단 실패 (공고 %s): %s", aid, e)
                if e.fatal:
                    stop = str(e)
                out[aid] = {**base, "method": "SEMANTIC", "fallback": f"내부 AI 판단 불가({e}), 의미 비교로 대체함"}
                continue
        out[aid] = {**base, "method": "SEMANTIC", "fallback": f"내부 AI 판단 불가({stop}), 의미 비교로 대체함"}
    return out
