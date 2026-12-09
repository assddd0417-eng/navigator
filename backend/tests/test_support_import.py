"""유사 기업 이력 CSV 올리기와 표본 표시."""
import psycopg
import pytest

from app.services import support_import
from tests.conftest import TEST_URL, as_user

PROGRAM = "이력올리기 시험사업"
BRN = "9998600061"


def test_parse_and_label():
    rows, errors = support_import.parse(
        "사업자번호,사업명,연도,결과,기관\n999-81-00015,부품국산화,2024,선정,국기연\n12345,x,2024,선정,\n"
        "9998100015,부품국산화,24,선정,\n9998100015,부품국산화,2024,보류,\n")
    assert [r["result"] for r in rows] == ["SELECTED"] and rows[0]["bizno"] == "9998100015"
    assert [e["line"] for e in errors] == [3, 4, 5]
    with pytest.raises(support_import.ImportError_):
        support_import.parse("사업명,연도\nx,2024\n")
    assert support_import.decode("사업자번호".encode("cp949")) == "사업자번호"
    assert support_import.sample_label(3, 3) == "가상 표본 기준 참고값"
    assert support_import.sample_label(4, 1) == "가상 표본 1곳 포함 참고값"
    assert support_import.sample_label(2, 0).startswith("실제 이력 기준")


async def test_upload_support_history(client):
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("DELETE FROM ax.organization WHERE business_reg_no = %s", (BRN,))
        oid = c.execute("INSERT INTO ax.organization (name, org_type, business_reg_no) VALUES ('(가상)이력시험', 'COMPANY', %s) "
                        "RETURNING id", (BRN,)).fetchone()[0]
        c.execute("INSERT INTO ax.company_profile (organization_id) VALUES (%s)", (oid,))
    csv_text = (f"사업자번호,사업명,연도,결과\n999-86-00061,{PROGRAM},2024,수행완료\n"
                f"{BRN},{PROGRAM},2024,수행완료\n000-00-00000,{PROGRAM},2024,선정\n{BRN},x,2024,모름\n")
    files = {"file": ("이력.csv", csv_text.encode("cp949"), "text/csv")}
    r = await client.post("/navigator/consult/route/support-history", files=files, headers=as_user(1))
    assert r.status_code == 403
    r = await client.post("/navigator/consult/route/support-history", files=files, headers=as_user(3))
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["inserted"], b["duplicates"], len(b["unmatched"]), len(b["errors"])) == (1, 1, 1, 1)
    assert b["sample"]["history_rows"] >= 1 and "label" in b["sample"]
    r = await client.get("/navigator/consult/route/similar-sample", headers=as_user(1))
    assert r.status_code == 200 and r.json()["companies"] >= 1
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        n = c.execute("SELECT count(*) FROM ax.company_support_history WHERE program_name = %s AND origin = 'INTERNAL'",
                      (PROGRAM,)).fetchone()[0]
        c.execute("DELETE FROM ax.organization WHERE business_reg_no = %s", (BRN,))
    assert n == 1
    bad = await client.post("/navigator/consult/route/support-history", headers=as_user(3),
                            files={"file": ("x.csv", "사업명\nx\n".encode(), "text/csv")})
    assert bad.status_code == 422
