"""공고문 평가표 뽑기, 상담 내용 없을 때 사업 목적 비교, 운영규정 출처."""
from datetime import date, timedelta

import psycopg
import pytest

from app.services import fit, regulation
from app.services.requirement_extract import extract_eval_items, extract_rules
from app.services.ratelimit import limiter
from tests.conftest import TEST_URL, as_user, manage_token

BRN = "9998712018"

# '26-1차 방산 중소기업 컨설팅 지원사업 공고문(방위사업청 공고 제2026-42호) 붙임5 를 PDF 에서 읽은 글자 그대로
TABLE = ("붙임 5 지원대상기업 선정평가표 보 평가항목 평 가 지 표 탁월 우수 미흡 통 부채비율 4.0 3.2 2.4 1.6 0.8 "
         "재무상황 매출액증가율 3.0 2.4 1.8 1.2 0.6 (10점) 매출액영업이익률 3.0 2.4 1.8 1.2 0.6 기술개발 실적, "
         "산업재산권 등 5 4 3 2 기술 보유 및 납품 실적 기술성 (15점) 보유기술의 국방분야 연계 가능성 10 9 8 7 6 5 4 3 "
         "기업이 요구하는 컨설팅 내용과 10 9 8 7 6 5 4 3 컨설팅의 본 지원사업 목적과의 부합성 목적성 (15점) 기업이 "
         "요구하는 컨설팅 내용 대비 5 4 3 2 컨설팅 주제, 목표 및 방향의 타당성 컨설팅 목표 달성을 위한 수행방안의 "
         "20 15 13 11 9 7 구체성 및 적정성 18 17 16 수행방안 (수행일수·일정·사후관리 방안 등 포함) 19 14 12 10 8 6 "
         "의 적정성 컨설턴트 적합성 20 15 13 11 9 7 (40점) (컨설팅 수행을 위한 경력, 전문성, 18 17 16 최근 5년간 "
         "컨설팅 실적 및 평가점수) 19 14 12 10 8 6 컨설팅 지원의 기대효과의 구체성 10 9 8 7 6 5 4 3 (정량적 성과, "
         "활동실적, 산출물 등) 기대효과 (20점) 컨설팅 지원을 통한 국방산업 진출 또는 10 9 8 7 6 5 4 3 경쟁력 개선 "
         "목표 달성 가능성 평점 계 ( ) 점 지원대상기업 선정의 우대·감점")


def test_eval_table_from_pdf_text():
    items = extract_eval_items("○ 평가항목 : [붙임5] 지원대상기업 선정평가표 참조\n\n" + TABLE)
    got = [(x["name"], x["points"], x["kind"], x["areas"]) for x in items]
    assert got == [("재무상황", 10, "CAPABILITY", ["BUSINESS"]), ("기술성", 15, "CAPABILITY", ["TECH", "DEFENSE"]),
                   ("목적성", 15, "PURPOSE", []), ("수행방안의 적정성", 40, "APPLICATION", []),
                   ("기대효과", 20, "APPLICATION", [])]
    assert items[0]["source_quote"].startswith("재무상황(10점): 부채비율")
    # 등급이 나온다 (역량 2개 + 사업 목적)
    rows = [{**x, "id": i} for i, x in enumerate(items)]
    r = fit.evaluate(rows, {"TECH": 80, "QUALITY": 50, "PRODUCTION": 50, "BUSINESS": 75, "DEFENSE": 60, "EXPORT": 0},
                     {"similarity": 0.6, "level": "PARTIAL", "label": "보통", "basis": "COMPANY"}, [])
    assert r["grade"] in ("상", "중", "하") and r["score"] is not None
    assert extract_rules(TABLE).eval_items == items


def test_eval_table_lines_and_noise():
    text = "평가항목 및 배점\n- 기술성(30점): 기술 수준\n- 사업화 계획(30점)\n- 국방 적용성 (20점)\n- 재무 건전성 (20점)\n합계 100점"
    assert [(x["name"], x["kind"]) for x in extract_eval_items(text)] == [
        ("기술성", "CAPABILITY"), ("사업화 계획", "APPLICATION"), ("국방 적용성", "CAPABILITY"),
        ("재무 건전성", "CAPABILITY")]
    assert extract_eval_items("사업 개요\n지원 금액 (10점) 이런 문장") == []
    assert extract_eval_items("평가 기준: 서면평가 후 대면평가") == []


def test_fit_reasons():
    none = fit.evaluate([], {}, None, [])
    assert none["grade_label"] == "평가 기준 없음" and none["no_grade_reason"] == "공고문에 평가 배점표가 없어 적합도 산정 안 함"
    app_only = fit.evaluate([{"id": 1, "name": "수행계획", "points": 100, "kind": "APPLICATION", "areas": []}], {}, None, [])
    assert "신청서 기반" in app_only["no_grade_reason"]
    item = [{"id": 1, "name": "사업 목적 부합", "points": 20, "kind": "PURPOSE", "areas": []}]
    r = fit.evaluate(item, {}, {"similarity": 0.62, "level": "FULL", "label": "높음", "basis": "COMPANY"}, [])
    assert r["items"][0]["basis"].startswith("상담 내용 없음, 기업 정보 기준")
    assert r["items"][0]["purpose_basis"] == "COMPANY" and r["score"] == 100


def test_source_label():
    r = {"title": "공통운영규정", "issuer": "방위사업청", "doc_no": "방위사업청훈령 제970호",
         "published_on": date(2026, 6, 25), "source_url": "https://www.law.go.kr/x"}
    assert regulation.source_label(r) == "방위사업청 · 공통운영규정(방위사업청훈령 제970호) · 게시 2026.06.25"
    assert regulation.source_label({"title": "x"}) is None


@pytest.fixture
async def org(client):
    limiter.reset()
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("DELETE FROM ax.organization WHERE business_reg_no = %s", (BRN,))
        c.execute("DELETE FROM ax.announcement WHERE announcement_no LIKE 'FX-%%'")
        c.execute("DELETE FROM ax.regulation WHERE title LIKE '시험 출처 규정%%'")
    r = await client.post("/navigator/companies", json={
        "business_reg_no": BRN, "company_name": "(가상)출처테크", "representative_name": "김가상",
        "opened_on": "2019-05-01", "email": f"{BRN}@example.com"})
    assert r.status_code == 201, r.text
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        oid = c.execute("SELECT id FROM ax.organization WHERE business_reg_no = %s", (BRN,)).fetchone()[0]
    yield oid
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("DELETE FROM ax.organization WHERE business_reg_no = %s", (BRN,))
        c.execute("DELETE FROM ax.announcement WHERE announcement_no LIKE 'FX-%%'")
        c.execute("DELETE FROM ax.regulation WHERE title LIKE '시험 출처 규정%%'")


async def test_company_basis_and_regulation_source(client, org):
    h = {"X-Manage-Token": await manage_token(client, BRN)}
    r = await client.patch("/navigator/manage/profile", headers=h, json={
        "company_size": "SME", "tax_delinquent": False, "insolvent": False,
        "products": [{"name": "군용 무전기 전원 모듈", "category": "COMPONENT", "is_defense": True}],
        "technologies": [{"tech_name": "고신뢰 전원 변환 설계", "trl": 6}]})
    assert r.status_code == 200, r.text
    reg = await client.post("/navigator/regulations", headers=as_user(3), json={
        "title": "시험 출처 규정", "kind": "COMMON", "issuer": "방위사업청", "doc_no": "방위사업청훈령 제970호",
        "published_on": "2026-06-25", "source_url": "https://www.law.go.kr/admRulLsInfoP.do?admRulSeq=2100000281134",
        "text": "제9조(지원기업 신청자격의 제한) 국세 또는 지방세를 체납 중인 자는 신청할 수 없다."})
    assert reg.status_code == 201, reg.text
    g = reg.json()
    assert g["issuer"] == "방위사업청" and g["source_label"].startswith("방위사업청 · 시험 출처 규정(방위사업청훈령 제970호)")
    await client.post(f"/navigator/regulations/{g['id']}/confirm", headers=as_user(3))
    assert any(x["source_label"] for x in (await client.get("/navigator/regulations", headers=as_user(1))).json())

    body = {"announcement_no": "FX-1", "title": "전원 모듈 국산화 컨설팅(가상)", "agency_name": "(가상)기관",
            "summary": "군 통신장비 전원 모듈 국산화와 신뢰성 향상", "receipt_end": (date.today() + timedelta(days=30)).isoformat(),
            "requirements": [{"req_type_code": "COMPANY_SIZE", "rule": {"allowed": ["SME"]}, "description": "중소기업",
                              "source_quote": "신청대상: 중소기업"}],
            "eval_items": [{"name": "사업 목적 부합", "points": 50, "kind": "PURPOSE"},
                           {"name": "수행계획", "points": 50, "kind": "APPLICATION"}]}
    r = await client.post("/navigator/announcements", json=body, headers=as_user(1))
    assert r.status_code == 201, r.text
    ann = r.json()["id"]
    res = (await client.post(f"/navigator/consult/companies/{org}/eligibility", headers=as_user(1),
                             json={"announcement_ids": [ann]})).json()["results"][0]
    p = next(x for x in res["fit"]["items"] if x["kind"] == "PURPOSE")
    assert p["purpose_basis"] == "COMPANY" and p["level"] is not None
    assert p["basis"].startswith("상담 내용 없음, 기업 정보 기준")
    assert res["fit"]["grade"] is not None
    tax = next(c for c in res["checks"] if c["regulation_ref"] and "제9조" in c["regulation_ref"])
    assert tax["regulation_source"]["issuer"] == "방위사업청"
    assert tax["regulation_source"]["url"].startswith("https://www.law.go.kr/")
    assert any(g["source"] and g["source"]["doc_no"] == "방위사업청훈령 제970호" for g in res["regulations"])

    res = (await client.post(f"/navigator/consult/companies/{org}/eligibility", headers=as_user(1),
                             json={"announcement_ids": [ann], "concern": "전원 모듈 국산화"})).json()["results"][0]
    assert next(x for x in res["fit"]["items"] if x["kind"] == "PURPOSE")["purpose_basis"] == "CONSULT"
