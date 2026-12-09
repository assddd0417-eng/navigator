"""유사 기업 성장 이력 표본. 지원사업 이력 CSV 올리기와 표본 상태.

  표본       성장경로의 유사 기업은 DB 의 모든 기업 중 D-STATE 점수가 가까운 기업이다 (services/route.py).
             기업 이름이 '(가상)' 으로 시작하면 가상 기업으로 센다. 표본이 모두 가상이면 '가상 표본 기준 참고값'.
  올리기     CSV 한 줄 = 기업 1곳의 지원사업 이력 1건. 사업자번호로 기존 기업에 붙이고(origin INTERNAL),
             같은 기업·사업명·연도는 다시 넣지 않는다. 다음 성장경로 실행부터 바로 계산에 쓰인다.
  열         사업자번호, 사업명, 연도, 결과 (필수) / 기관, 지원금액 (선택)
  결과       신청 · 선정 · 수행완료 · 성공 · 탈락 (APPLIED 등 코드도 받음). 선정·수행완료·성공만 참여로 센다
"""
from __future__ import annotations

import csv
import io
import re

from psycopg import AsyncConnection

VIRTUAL_PREFIX = "(가상)"
RESULT_IN = {"신청": "APPLIED", "선정": "SELECTED", "수행완료": "COMPLETED", "완료": "COMPLETED",
             "성공": "SUCCESS", "탈락": "FAILED", "미선정": "FAILED", "실패": "FAILED"}
CODES = {"APPLIED", "SELECTED", "COMPLETED", "SUCCESS", "FAILED"}
HEADER = {"사업자번호": "bizno", "사업자등록번호": "bizno", "사업명": "program_name", "지원사업": "program_name",
          "연도": "year", "결과": "result", "기관": "agency", "지원금액": "amount_krw", "금액": "amount_krw"}
REQUIRED = ("bizno", "program_name", "year", "result")
MAX_ROWS = 5000


class ImportError_(ValueError):
    pass


def is_virtual(name: str | None) -> bool:
    return (name or "").startswith(VIRTUAL_PREFIX)


def sample_label(total: int, virtual: int) -> str:
    if not total:
        return "유사 기업 없음"
    if virtual == total:
        return "가상 표본 기준 참고값"
    if virtual:
        return f"가상 표본 {virtual}곳 포함 참고값"
    return f"실제 이력 기준 (표본 {total}곳)"


def decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ImportError_("글자 인코딩을 알 수 없음 (UTF-8·CP949 CSV 필요)")


def parse(text: str) -> tuple[list[dict], list[dict]]:
    """CSV → (행, 오류). 행: {line, bizno, program_name, year, result, agency, amount_krw}."""
    reader = csv.reader(io.StringIO(text))
    try:
        head = next(reader)
    except StopIteration:
        raise ImportError_("빈 파일") from None
    cols = [HEADER.get(re.sub(r"\s", "", h)) for h in head]
    missing = [k for k in REQUIRED if k not in cols]
    if missing:
        ko = {v: k for k, v in reversed(list(HEADER.items()))}
        raise ImportError_("필수 열 없음: " + ", ".join(ko[m] for m in missing))
    rows, errors = [], []
    for n, raw in enumerate(reader, start=2):
        if not any(c.strip() for c in raw):
            continue
        if len(rows) + len(errors) >= MAX_ROWS:
            raise ImportError_(f"한 번에 {MAX_ROWS}줄까지 올릴 수 있음")
        v = {k: (raw[i].strip() if i < len(raw) else "") for i, k in enumerate(cols) if k}
        bizno = re.sub(r"\D", "", v.get("bizno", ""))
        result = RESULT_IN.get(re.sub(r"\s", "", v.get("result", "")), v.get("result", "").upper())
        year = re.sub(r"\D", "", v.get("year", ""))
        amount = re.sub(r"[^\d]", "", v.get("amount_krw", ""))
        why = ("사업자번호 10자리 아님" if len(bizno) != 10 else
               "사업명 없음" if not v.get("program_name") else
               "연도 형식 아님" if not (len(year) == 4 and 1990 <= int(year) <= 2100) else
               "결과 값 아님 (신청·선정·수행완료·성공·탈락)" if result not in CODES else None)
        if why:
            errors.append({"line": n, "reason": why})
            continue
        rows.append({"line": n, "bizno": bizno, "program_name": v["program_name"][:300], "year": int(year),
                     "result": result, "agency": v.get("agency") or None,
                     "amount_krw": int(amount) if amount else None})
    return rows, errors


async def import_csv(conn: AsyncConnection, data: bytes) -> dict:
    rows, errors = parse(decode(data))
    orgs = {r["business_reg_no"]: r for r in await (await conn.execute(
        """SELECT o.id, o.name, o.business_reg_no FROM ax.organization o
             JOIN ax.company_profile cp ON cp.organization_id = o.id
            WHERE o.org_type = 'COMPANY' AND o.business_reg_no = ANY(%s)""",
        (sorted({r["bizno"] for r in rows}),))).fetchall()}
    inserted, duplicates, unmatched = 0, 0, []
    for r in rows:
        org = orgs.get(r["bizno"])
        if org is None:
            unmatched.append({"line": r["line"], "bizno": r["bizno"]})
            continue
        cur = await conn.execute(
            """INSERT INTO ax.company_support_history (organization_id, program_name, agency, year, result,
                                                       amount_krw, origin)
               SELECT %(org)s, %(name)s, %(agency)s, %(year)s, %(result)s, %(amount)s, 'INTERNAL'
                WHERE NOT EXISTS (SELECT 1 FROM ax.company_support_history
                                   WHERE organization_id = %(org)s AND program_name = %(name)s AND year = %(year)s)""",
            {"org": org["id"], "name": r["program_name"], "agency": r["agency"], "year": r["year"],
             "result": r["result"], "amount": r["amount_krw"]})
        if cur.rowcount:
            inserted += 1
        else:
            duplicates += 1
    return {"rows": len(rows) + len(errors), "inserted": inserted, "duplicates": duplicates,
            "unmatched": unmatched, "errors": errors, "sample": await sample_status(conn)}


async def sample_status(conn: AsyncConnection) -> dict:
    """유사 기업 계산에 쓰는 전체 표본 (기업 수·가상 기업 수·이력 건수)."""
    r = await (await conn.execute(
        """SELECT count(*) AS companies,
                  count(*) FILTER (WHERE o.name LIKE %(p)s) AS virtual,
                  (SELECT count(*) FROM ax.company_support_history s JOIN ax.organization x ON x.id = s.organization_id
                    WHERE x.org_type = 'COMPANY' AND x.is_active) AS history_rows,
                  (SELECT count(*) FROM ax.company_support_history s JOIN ax.organization x ON x.id = s.organization_id
                    WHERE x.org_type = 'COMPANY' AND x.is_active AND x.name NOT LIKE %(p)s) AS real_history_rows
             FROM ax.organization o JOIN ax.company_profile cp ON cp.organization_id = o.id
            WHERE o.is_active AND o.org_type = 'COMPANY'""", {"p": VIRTUAL_PREFIX + "%"})).fetchone()
    return {**r, "label": sample_label(r["companies"], r["virtual"])}
