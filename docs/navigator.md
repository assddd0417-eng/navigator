# Navigator

기업이 사업자번호로 지원 가능한 공고를 찾고, 기관 담당자가 공고별로 적합 기업을 보는 기능.
기업은 로그인 없이 쓴다. 회사 정보 화면은 사업자번호로 조회한 뒤 등록 이메일로 받은 6자리 확인 코드를 넣어야 열린다. 담당자는 로그인한다 (역할 `STAFF`, `PROGRAM_OWNER`, `AX_ADMIN`. 아래 '서비스 정의와 역할').

## 구성

| 구분 | 위치 |
|------|------|
| 스키마 | `db/migrations/0001_schema.sql` (기관·사용자, 공고·공고문 원문, 기업 정보, 판정·추천, 알림·권유, 외부 수집) |
| 기업 API | `backend/app/routers/navigator.py` |
| 공고 API | `backend/app/routers/announcements.py`, 요건 형식 `backend/app/schemas/announcements.py` (`RULE_MODELS`) |
| 매칭 API | `backend/app/routers/navigator_matching.py` |
| 알림 | `backend/app/routers/navigator_alerts.py`, `backend/app/services/navigator_alerts.py` |
| 판정 | `backend/app/services/eligibility.py` (DB 없이 테스트 가능한 순수 함수) |
| 매칭 | `backend/app/services/navigator_matching.py`, 벡터 `navigator_embedding.py` |
| 기업 상담 API | `backend/app/routers/consult.py` |
| D-STATE 진단 | `backend/app/services/dstate.py` (DB 없이 테스트 가능한 순수 함수 + 조회) |
| 외부 수집 | 연결 부품 `backend/app/services/external/{nts,kipris,dart,bizinfo}.py` (mock 데이터 `fixtures/*_mock.json`), 실행 `services/collector.py`, API `routers/navigator_sources.py`, 명령 `python -m app.collect` |
| 관리 링크 / 메일 | `services/access_link.py` / `services/mailer.py` |
| 화면 | `frontend/src/pages/navigator/`, `frontend/src/pages/admin/NavigatorStaffPage.tsx`, `NavigatorSourcesPage.tsx`, 표기 기준 [navigator_ux.md](navigator_ux.md) |
| 테스트 데이터 | `seeds/navigator_companies.sql`, `seeds/navigator_announcements.sql` (재실행 가능) |
| 검증 | 가상 기업 20곳 × 공고 5건 정답 `seeds/navigator_eval/corpus.json`, 측정 `python -m app.navigator_eval`, 결과 [navigator_eval.md](navigator_eval.md) |

## 검증 데이터

국기원·국기연 내부 자료(기업 DB, 과제·지원 이력, 실제 상담 기록)는 받을 수 없다. 그래서 모든 검증은 합성 데이터로 했다.

- 기업: 가상 기업 101~103 (`seeds/navigator_companies.sql`, 상담용 `navigator_consult.sql`) 과 검증용 111~127 (`seeds/navigator_eval/corpus.json`). 이름에 `(가상)` 을 붙였다.
- 공고: 가상 공고 101~107. 실제 공고 평가표·자격요건 문구를 본떠 만들었다. 조건 뽑기 규칙만 공개된 실제 공고 48건 글자로 확인했다.
- 운영규정: `navigator_regulation.sql` 은 실제 공개 규정(방위사업청훈령 제970호 「방위산업 진입을 위한 지원사업 공통운영규정」, 국가법령정보센터) 조문을 출처(기관·문서명·게시일·주소)와 함께 넣는다.
- 연계 기준표: `navigator_route.sql` 의 가상 기준.
- 정확도 수치(판정 일치, 상위 K 포함률, 관련도 경계)는 모두 합성 100쌍 기준이다 ([navigator_eval.md](navigator_eval.md)). 실제 데이터로 다시 재는 일은 기관 설치 뒤 기관이 한다.

기존 테이블은 컬럼 추가만 했다. 사업자번호는 `organization.business_reg_no` 를 숫자 10자리로 쓴다.
기존 코드 변경은 `routers/documents.py` 의 문서 저장 부분을 `store_document`, `parse_file` 로 분리한 것과 `reembed` 에 새 벡터 테이블을 추가한 것뿐이다.

## 서비스 정의와 역할

서비스 명칭은 **AI 기반 방산기업 성장경로 서비스**다. 방산기업의 기업정보와 지원사업 공고·지침을 함께 분석해 성장준비도 진단과 자격요건 검토를 돕고, 맞춤형 지원사업과 단계별 성장경로를 안내한다.

- 대상: 기업지원 상담 담당자, 지원사업 소관부서
- 주요 기능
  - A. 성장역량 진단 (D-STATE): 기업정보 조회, 미확보 정보 보완, 6대 성장준비도 점수와 강점·부족역량 도출
  - B. 지원사업 자격검토: 공고·지침의 신청·제외요건 추출, 기업정보와 대조한 충족·미충족·확인 필요 판정, 적합도
  - C. 맞춤형 성장경로 추천 (D-ROUTE): 적합 지원사업과 추천·미추천 사유, 현재·다음·중장기 경로와 준비사항

| 역할 코드 | 이름 | 시드 사용자 (`X-User-Id`) | 할 수 있는 일 |
|-----------|------|---------------------------|---------------|
| `STAFF` | 기업지원 담당자 | 1 (`staff`) | 기업 상담 전 과정 (진단, 자격검토, 경로 추천, 상담결과서 작성·확정), 상담 기업 검색, 상담 요청 관리, 공고 등록·조건 확인, 외부 수집 실행, 이력 점검 조회, 기준 보기 |
| `PROGRAM_OWNER` | 지원사업 소관부서 | 3 (`owner`) | 공고 등록·조건 확인, 외부 수집 실행, 연계 기준 수정, 기준 보기 |
| `AX_ADMIN` | AX 주관부서 | 4 (`ax`) | 이력 점검 조회, 연계 기준 수정, 기업정보 열람 권한 지정, 상담 기업 검색, 기준 보기. 열람 권한의 제한을 받지 않는다 |

역할 검사는 `require_roles` 가 한다. 역할이 필요한 API 는 역할이 없는 사용자에게 403 을 준다 (시드 사용자 2 `viewer` 가 그렇다). `ADMIN` 역할이 있으면 모든 역할 권한을 가지며, 시드에는 없다. 기준 보기는 `GET /navigator/consult/dstate/rules`, `GET /navigator/consult/route/rules`, `GET /navigator/service/info` 를 뜻한다. 기업별 상담 실행과 결과서 확정은 `STAFF` 만 한다.

### AI 자율성 등급

AI 는 등급이 정한 범위 안에서만 처리한다. 결과 화면에는 등급과 확정 관문을 표시한다. 등급과 관문은 `GET /navigator/service/info` 의 `levels`, `gates` 에 있고, 주체별 역할 분담 (RACI) 표도 같은 응답의 `raci` 에 있다.

| 등급 | 이름 | 범위 | 기능 | 확정 관문 (확정 주체) |
|------|------|------|------|------|
| L1 | 조력 | 기업정보 확인, 진단, 자격 판단과 근거 제시까지만 한다. 확정과 기업 안내는 담당자가 한다 | A 진단, B 자격검토 | 진단 확인 관문, 자격 확정 관문 (기업지원 담당자) |
| L2 | 수동승인 | 경로 추천과 상담결과서 초안을 만든다. 담당자가 확정한 내용만 기업에 안내한다 | C 성장경로 추천 | 추천결과 확정 관문 (기업지원 담당자) |
| L3 | 조건부자율 | 확정된 기준 안에서 판단기준 반영과 상담이력 기록을 자동으로 한다. 자격 판정과 사업 선정에는 쓰지 않는다 | 판단기준 반영, 상담이력 기록 | 판단기준 반영 (지원사업 소관부서), 상담이력 기록 (AX 주관부서) |

### 기업정보 열람 권한

기업마다 볼 수 있는 부서를 `ax.company_access` 에 둔다.

- 행이 없으면 모든 담당 부서가 본다.
- 행이 하나라도 있으면 지정된 부서 (사용자의 소속 부서) 와 AX 주관부서만 본다.
- `AX_ADMIN` 은 지정과 관계없이 모든 기업을 본다.
- 지정: `PUT /navigator/consult/companies/{org_id}/access` (`AX_ADMIN`). 본문은 `{"department_ids": [1, 3]}` 이다. 빈 배열이면 제한을 푼다. 없는 부서 ID 가 섞이면 422 를 준다. 현재 설정은 `GET` 으로 본다.
- 적용 범위: 상담 기업 검색 (`GET /navigator/consult/companies`), 상담 요청 목록 (`GET /navigator/consult/requests`, 볼 수 없는 기업의 요청은 빠진다), 기업별 상담 API (`/navigator/consult/companies/{org_id}/...`), 상담 한 건 API (`/navigator/consult/consultations/{cid}...`). 권한이 없으면 403 이다.

## API

### 기업 (로그인 없음)

| 메서드·경로 | 인증 | 설명 |
|-------------|------|------|
| `POST /navigator/companies` | - | 등록. 사업자번호 검증 → 국세청 진위확인 → 저장. 응답 `manage_token` 으로 등록한 사람이 바로 회사 정보 화면을 연다 |
| `GET /navigator/companies/{brn}` | - | 공개 정보: 상호, 진위확인 결과, 휴·폐업, 특허 |
| `GET /navigator/companies/{brn}/matches` | - | 공개 정보 기준 추천 공고 (아래 '공개 조회' 참고) |
| `POST /navigator/companies/{brn}/login-code` | - | 등록 이메일로 확인 코드 6자리 발송 (10분 유효, 1분에 한 번). `NAVIGATOR_DEV_EXPOSE_LINK=true` 면 응답에 `dev_code` |
| `POST /navigator/companies/{brn}/login` | - | `{"code":"123456"}` 맞으면 관리 토큰. 틀림 400, 만료·사용함·5번 틀림 410 |
| `POST /navigator/companies/{brn}/access-link` | - | 관리 링크 재발송. 등록 이메일로만 보냄 |
| `GET /navigator/manage/profile` | 관리 링크 | 전체 프로필 (신용등급, 매출, 인증, R&D 이력, 제품, 보유 기술, 지원사업 이력, 증빙, 값 출처) |
| `PATCH /navigator/manage/profile` | 관리 링크 | 수정. 보낸 필드만 반영, 출처는 SELF. 목록(`products`·`technologies`·`support_history` 포함)은 자가입력 행만 교체 |
| `POST /navigator/manage/evidence` | 관리 링크 | 증빙 파일(PDF·HWP·HWPX) → 종류·번호·날짜·등급을 뽑아 반환. 같은 파일은 한 번만 |
| `DELETE /navigator/manage/evidence/{id}` | 관리 링크 | 증빙 삭제 (연결된 인증·등급은 증빙 없음으로) |
| `POST /navigator/manage/matches?include_closed=&refresh=` | 관리 링크 | 내 추천 공고. 당일 결과가 있고 이후 변경이 없으면 재사용 |
| `POST /navigator/manage/past-matches?refresh=` | 관리 링크 | 참여할 수 있었던 사업: 최근 마감 공고 중 적합·확인 필요. 공고마다 `next_round`(같은 사업의 지금 열린 공고), `participated` |
| `GET /navigator/manage/questions` | 관리 링크 | 보완질문 (부적격 공고 제외, 요건당 1회). `answer_type`: `integer` / `boolean` |
| `POST /navigator/manage/answers` | 관리 링크 | `{"answers":[{"requirement_id":1,"value":7}]}` 저장 후 재판정 결과 반환 |
| `GET /navigator/manage/dstate` | 관리 링크 | D-STATE 진단 보완 질문과 지금 값. 점수는 보여 주지 않음 |
| `PUT /navigator/manage/dstate` | 관리 링크 | 진단 보완 답변 `{"values":{...}}` 저장 (출처 SELF). `null` 이면 지움 |
| `GET /navigator/manage/consultations` | 관리 링크 | 기업 화면: 확정한 상담결과 최근 10건 (적합도는 등급만)과 내 상담 요청 목록 |
| `POST /navigator/manage/consult-requests` | 관리 링크 | 상담 요청 `{concern, interest, contact_name, contact_phone}`. 출처는 SELF |

관리 링크는 `X-Manage-Token` 헤더로 보낸다.

### 공고

| 메서드·경로 | 인증 | 설명 |
|-------------|------|------|
| `GET /navigator/announcements?receipt_state=&q=&review=` | - | 목록. 비로그인은 PUBLISHED 만. 담당자는 `review=PENDING`(조건 확인 전)·`DONE` |
| `GET /navigator/announcements/{id}` | - | 상세 (자격요건·우대 가점, 원문 인용·쪽, 요구기술, 평가항목, 기업부담, 제출서류) |
| `GET /navigator/announcements/{id}/chunks?q=` | - | 공고문 원문 청크 |
| `POST /navigator/announcements` | 담당자 | 직접 등록. 요건 하나라도 형식 오류면 전체 롤백 |
| `POST /navigator/announcements/upload` | 담당자 | 공고문 PDF → 원문 청크 저장 → DRAFT 공고 |
| `PATCH /navigator/announcements/{id}` | 담당자 | 수정. `status` 로 PUBLISHED / CANCELLED |
| `POST .../requirements`, `PATCH`·`DELETE .../requirements/{rid}` | 담당자 | 자격요건 (`evidence.chunk_id` 로 원문 연결) |
| `POST .../tech-needs`, `DELETE .../tech-needs/{tid}` | 담당자 | 요구기술 |
| `POST /navigator/announcements/text` | 담당자 | 공고문 글자를 붙여 넣어 작성중 공고 만들기 |
| `GET /navigator/announcements/{id}/source` | 담당자 | 게시글 본문 + 첨부에서 뽑은 글자 (PDF 로 올린 공고는 청크를 이어 붙임) |
| `POST /navigator/announcements/{id}/extract` | 담당자 | 조건·접수기간·지원 한도·지원 기간·대상·목적 후보. 저장 안 함 |
| `PUT /navigator/announcements/{id}/review` | 담당자 | 확인 저장: 공고 칸 수정 + 조건·요구기술 통째 교체 + 확인 표시, `publish: true` 면 공개(조건 0개면 422) |
| `GET /navigator/announcements/requirement-types` | 담당자 | 조건 종류·인증 코드 |

- 등록 `POST /navigator/announcements` 은 최상위에 `company_burden`, `submit_documents`, `eval_items` 를 받는다. 확인 저장 `PUT .../review` 는 `fields.company_burden`, `fields.submit_documents` 와 `eval_items` 를 받는다. `eval_items` 를 생략하면 기존 평가항목을 그대로 둔다 (배열을 보내면 통째로 바꾼다).
- 요건의 `bonus_points` (우대 요건 충족 시 가점, 0~100) 은 두 API 의 `requirements` 항목에 넣는다.
- `submit_documents` 는 `[{"name": "중소기업 확인서", "required": true}]` 형식.

담당자 = `STAFF`, `PROGRAM_OWNER`. 접수 상태(UPCOMING / OPEN / CLOSED)는 날짜로 계산한다 (`v_announcement`).

### 매칭 (담당자)

| 메서드·경로 | 설명 |
|-------------|------|
| `POST /navigator/matching/announcements/{id}?verdict=` | 공고 → 기업 매칭 실행 |
| `GET /navigator/matching/announcements/{id}` | 해당 공고의 마지막 실행 결과 (없으면 `run: null`) |
| `POST /navigator/matching/companies/{org_id}?include_closed=&past=` | 기업 → 공고 매칭. `past=true` 면 최근 마감 공고만 |
| `GET /navigator/matching/companies/{org_id}/profile` | 기업 프로필 (이메일 마스킹) |
| `GET /navigator/matching/runs/{run_id}` | 저장된 실행 조회 |

### 기업 상담 (담당자)

| 메서드·경로 | 설명 |
|-------------|------|
| `GET /navigator/consult/companies?q=` | 상담 기업 찾기: 상호 또는 사업자번호 일부. 빈 값이면 최근 수정 순. 열람 권한 적용. 역할: `STAFF`·`AX_ADMIN` |
| `GET /navigator/consult/dstate/rules` | 진단 기준: 영역별 산정식, 상태유형 조건, 변수사전. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `GET /navigator/consult/companies/{org_id}/dstate` | 지금 값으로 진단. 저장 안 함 |
| `POST /navigator/consult/companies/{org_id}/dstate` | 진단 실행 후 이력 저장. 응답에 직전 진단 `previous` 포함 |
| `PUT /navigator/consult/companies/{org_id}/dstate/values` | 담당자 확인값 `{"values":{...}}` 저장 (출처 STAFF). `null` 이면 지움 |
| `GET /navigator/consult/companies/{org_id}/diagnoses` | 진단 이력 (최신 순) |
| `POST /navigator/consult/companies/{org_id}/eligibility` | 요청 본문 `{concern, announcement_ids, include_closed}`. 공고별 신청 가능 여부·적합도·근거·보완 포인트·신청 안내. 저장 안 함. 자세한 내용은 [자격검토 (상담)](#자격검토-상담) |
| `POST /navigator/consult/companies/{org_id}/route` | 요청 본문 `{concern}`. 성장단계별 목표·추천 사업 (준비상태)·준비과제·근거·미추천 사유·경로 요약. 저장 안 함. 자세한 내용은 [성장경로 (상담)](#성장경로-상담) |
| `GET /navigator/consult/route/rules` | 성장단계와 지원사업 연계 기준표. 연계 기준이 없는 사업도 함께 나온다. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `PUT /navigator/consult/route/programs/{program_id}` | 사업의 연계 기준 저장 (`stage_code`, `next_program_ids`, `entry_condition`, `entry_min_scores`, `prep_tasks`, `expected_output`, `repeatable`, `sort_order`). 응답은 기준표 전체. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `DELETE /navigator/consult/route/programs/{program_id}` | 사업의 연계 기준 삭제. 사업 자체는 남는다. 204. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `GET /navigator/consult/requests?status=` | 상담 요청 목록. `REQUESTED` 가 먼저 나온다. 볼 수 없는 기업의 요청은 빠진다 (열람 권한) |
| `POST /navigator/consult/companies/{org_id}/requests` | 전화·방문 요청을 담당자가 대신 등록 `{concern, interest, contact_name, contact_phone}`. 출처는 STAFF |
| `PATCH /navigator/consult/requests/{req_id}` | 요청 상태 `{status}`: `REQUESTED`, `IN_PROGRESS`, `DONE`, `CANCELED` |
| `GET /navigator/consult/companies/{org_id}/consultations` | 상담 이력 (최신 순): 과업, 상태, 총점, 판정 집계, 판정·결과서 수정 여부, 의견 |
| `POST /navigator/consult/companies/{org_id}/consultations` | 요청 본문 `{task, concern, request_id}`. `task` 는 A(진단), B(자격검토 추가), C(성장경로 추가), 기본 C. 진단을 저장하고 결과 스냅샷과 결과서 초안을 남긴다. `request_id` 를 넣으면 요청이 상담 중으로 바뀐다. 자세한 내용은 [상담 이력과 상담결과서](#상담-이력과-상담결과서) |
| `GET /navigator/consult/consultations/{cid}` | 상담 한 건: 스냅샷, 결과서 초안 `draft` 와 고친 본 `report`, 판정 수정 `overrides`, 직전 상담과 비교 `compare` |
| `PUT /navigator/consult/consultations/{cid}` | 담당자 수정 `{report, overrides, feedback}`. 확정 전에만 된다. 판정 수정은 사유 필수. 확정 후에는 409 |
| `GET /navigator/consult/consultations/{cid}/report.pdf` | 상담결과서 PDF (담당자 판본). 저장한 결과서 그대로, 점수 병기. 자세한 내용은 [결과서 파일](#결과서-파일) |
| `POST /navigator/consult/consultations/{cid}/confirm` | 확정 `{notify}`. 기업 화면에 보이고 요청은 `DONE` 이 된다. `notify: true` 면 등록 이메일로 안내. 되돌릴 수 없다 |
| `GET /navigator/consult/review-log?limit=` | 이력 점검: 판정을 바꾸거나 결과서를 고치거나 의견을 남긴 상담 (최대 500건). 역할: `STAFF`·`AX_ADMIN` |
| `GET /navigator/service/info` | 서비스 정의, 주체별 역할 (RACI), AI 자율성 등급, 확정 관문. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `GET /navigator/consult/companies/{org_id}/access` | 기업정보 열람 부서와 지정 여부. 열람 권한이 없으면 403. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `PUT /navigator/consult/companies/{org_id}/access` | 열람 부서 지정 `{"department_ids": [...]}`. 빈 배열이면 모든 담당 부서가 본다. 응답은 지정 결과. 역할: `AX_ADMIN` |

### 판정기준·진단 변수사전·보완자료

| 메서드·경로 | 설명 |
|-------------|------|
| `GET /navigator/consult/criteria` | 공고문 점검 항목·판정 기준 (사용 중 버전) 과 버전 이력. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `PUT /navigator/consult/criteria` | 새 버전 저장 `{capability_full, capability_partial, grade_high, grade_mid, partial_ratio, check_items, note}`. 바로 적용. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `POST /navigator/consult/criteria/versions/{version}/activate` | 예전 버전으로 되돌리기. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `GET /navigator/consult/dstate/variables` | 진단 변수사전 (고친 사람·시각 포함). 역할: 셋 다 |
| `PUT /navigator/consult/dstate/variables/{code}` | 변수 이름·정의·증빙 원천·보완 질문·선택지 이름 수정. 역할: `AX_ADMIN` |
| `GET /navigator/consult/companies/{org_id}/evidence` | 기업 제출 증빙과 담당자 첨부 보완자료 |
| `POST /navigator/consult/companies/{org_id}/evidence` | 상담 중 보완자료 첨부 (multipart `file`, `note`). 글자와 찾은 값만 남긴다 |
| `DELETE /navigator/consult/companies/{org_id}/evidence/{id}` | 담당자 첨부 자료 삭제. 기업 제출 증빙은 403 |

상담 실행 (`POST .../consultations`) 에 `evidence_ids` 를 주면 그 자료를 상담에 묶고, 상담 한 건 조회의 `evidence` 에 나온다.

### 운영규정·지침 (소관부서)

| 메서드·경로 | 설명 |
|-------------|------|
| `GET /navigator/regulations` | 규정 목록: 종류, 사업, 조문 수, 참여제한 조문 수, 확인일. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `GET /navigator/regulations/search?q=&program_id=` | 조문 검색 (관련도·낱말 겹침·점수). 역할: 셋 다 |
| `GET /navigator/regulations/{id}` | 규정과 조문 전체. 역할: 셋 다 |
| `POST /navigator/regulations/preview` | `{text}` 를 조문으로 나누고 참여제한 후보를 붙여 돌려준다. 저장 안 함. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `POST /navigator/regulations` | 등록 `{title, kind, program_id, version_label, effective_on, source_url, text 또는 articles}`. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `PUT /navigator/regulations/{id}` | 수정. `articles` 를 주면 조문 전체를 바꾸고 확인일을 지운다. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `POST /navigator/regulations/{id}/confirm` | 소관부서 확인 (확인일 기록). 역할: `PROGRAM_OWNER`·`AX_ADMIN` |
| `DELETE /navigator/regulations/{id}` | 삭제. 204. 역할: `PROGRAM_OWNER`·`AX_ADMIN` |

### AI 관리 (AX 주관부서)

| 메서드·경로 | 설명 |
|-------------|------|
| `GET /navigator/ai/prompts` | 프롬프트 전체 버전과 AI 판단 사용 여부 `mode`. 역할: `STAFF`·`PROGRAM_OWNER`·`AX_ADMIN` |
| `POST /navigator/ai/prompts/{code}` | 새 버전 저장 `{title, system_text, guide_text, note}`. 빈 항목은 지금 버전 값을 쓴다. 저장하면 바로 사용. 역할: `AX_ADMIN` |
| `POST /navigator/ai/prompts/{code}/versions/{id}/activate` | 예전 버전으로 되돌리기. 역할: `AX_ADMIN` |
| `GET /navigator/ai/calls?purpose=&limit=` | AI 호출 기록과 집계. `per_task` 는 상담 업무별 호출 수와 기준 (진단 0, 자격 1, 종합 2). 역할: `AX_ADMIN` |

`code` 는 `ELIGIBILITY_JUDGE` (자격 판단 지침), `REPORT_DRAFT` (상담결과서 템플릿).

표에 역할이 적히지 않은 행은 `STAFF` 만 쓴다. 역할별 권한은 위 '서비스 정의와 역할'과 '기업정보 열람 권한'을 본다.

### 알림

| 메서드·경로 | 인증 | 설명 |
|-------------|------|------|
| `GET /navigator/manage/subscriptions` | 관리 링크 | 수신자 목록 |
| `POST /navigator/manage/subscriptions` | 관리 링크 | 수신자 추가 `{email, keywords, min_score, include_needs_info, channels}` |
| `PATCH`·`DELETE /navigator/manage/subscriptions/{id}` | 관리 링크 | 설정 변경, 켜기·끄기(`is_active`), 삭제 |
| `POST /navigator/manage/subscriptions/{id}/confirm-mail` | 관리 링크 | 확인 메일 재발송 (미확인·수신 거부 상태만) |
| `GET /navigator/manage/alerts` | 관리 링크 | 화면 알림 (공고당 1건), `unread` |
| `POST /navigator/manage/alerts/read` | 관리 링크 | 읽음 처리 `{announcement_ids}` (생략하면 전체) |
| `POST /navigator/subscriptions/confirm` | 메일 링크 | `{token}` 수신 확인 |
| `POST /navigator/subscriptions/unsubscribe` | 메일 링크 | `{token}` 수신 거부 |
| `PUT /navigator/manage/outreach-consent` | 관리 링크 | `{consent}` 기관 담당자의 참여 권유 메일 받기 |
| `POST /navigator/outreach/optout` | 메일 링크 | `{token}` 참여 권유 수신 거부 (동의 해제) |
| `GET /navigator/matching/announcements/{id}/outreach` | 담당자 | 마지막 매칭의 적합·확인 필요 기업, 권유 동의, 보낸 기록 |
| `POST /navigator/matching/announcements/{id}/outreach` | 담당자 | `{organization_ids, note}` 권유 메일. 못 보낸 기업은 `skipped` 에 이유 |
| `GET /navigator/alerts/announcements/{id}` | 담당자 | 공고별 발송 현황 (받는 사람은 가린 주소) |
| `POST /navigator/alerts/announcements/{id}` | 담당자 | 아직 안 보낸 구독 기업에 발송 |

결과 행: `rank`, `verdict`, `total_score`, `scores`, `checks`(요건별 판정·사유·보완질문·원문), `questions`, `evidence`, `rationale`.

### 외부 수집 (STAFF·PROGRAM_OWNER)

| 메서드·경로 | 설명 |
|-------------|------|
| `GET /navigator/sources` | 출처별 모드(mock/live), 주기, 마지막 수집 결과, 다음 주기 |
| `GET /navigator/sources/jobs?source=` | 수집 기록 |
| `POST /navigator/sources/{code}/run?organization_id=` | 지금 수집. 기업 지정은 NTS_BIZ·KIPRIS·DART 만 |
| `GET /navigator/sources/companies/{org_id}/external-ids` | 기업의 DART 고유번호·KIPRIS 특허고객번호 |
| `PUT /navigator/sources/companies/{org_id}/external-ids/{code}` | 동명 회사가 섞일 때 직접 지정 `{external_id}` |

## 외부 수집

| 코드 | 출처 | 주기 | 반영 |
|------|------|------|------|
| `NTS_BIZ` | 국세청 사업자 상태조회 | 30일 | `company_profile.business_status`, 값 출처(확인됨). 100건씩 묶어 조회 |
| `KIPRIS` | KIPRIS Plus | 7일 | `company_patent` (origin EXTERNAL, 확인됨). 같은 출원번호의 자가입력 행은 외부값으로 바뀜 |
| `DART` | OpenDART | 30일 | 매출·직원 수·기준연도를 값 출처(확인됨)로. 판정은 확인된 외부값 우선 |
| `BIZINFO` | 기업마당 지원사업 | 1일 | `announcement` 작성중(DRAFT, source_kind EXTERNAL). 담당자가 요건 입력 후 공개하면 알림 |
| `KRIT` (꺼 둠) | 국방기술진흥연구소 공지사항 (www.krit.re.kr) | 1일 | `announcement` 작성중 + 본문(`body_text`)·게시일·묶음 키, 첨부 글자는 `announcement_attachment` |

외부 수집은 실제 API 로 연결되는 출처(국세청·KIPRIS·DART·기업마당)만 쓴다. API 가 없는 출처는 `0002_external_source_api_only.sql` 에서 `external_source.is_active = false` 로 꺼 두었고, 꺼진 출처는 화면 목록·수집 기록·주기 실행·지금 수집에서 모두 빠진다(행과 지난 기록은 남음).

- 꺼 둔 출처: NICE·KED(유료 계약), NTIS(비용 확인), 인증서 PDF 업로드(연결 부품 없음, 기업 화면의 증빙 올리기는 그대로), KRIT(API 없이 홈페이지를 읽음).
- KRIT 연결 부품(`services/external/krit.py`)과 수집 코드는 남겨 두었다. 다시 쓰려면 `UPDATE ax.external_source SET is_active = true WHERE code = 'KRIT';`. 국기원 공고는 담당자가 "공고 등록·조건 확인"에서 붙여넣어 등록한다.

- 한 번 실행 = `external_fetch_job` 1행, 받은 원본은 `external_raw_record` 에 그대로. 실패하면 반영은 롤백하고 FAILED 와 오류를 남긴다.
- 자동 수집: 서버가 `COLLECT_AUTO_MINUTES`(기본 60)분마다 주기가 된 출처를 수집한다 (출처별 마지막 주기 실행 뒤 `fetch_interval` 이 지난 것만: 국세청·DART 30일, KIPRIS 7일, 기업마당 1일). 0 이면 끔. 화면에는 수동 실행 버튼이 없다 (필요하면 `POST /navigator/sources/{code}/run` 또는 `python -m app.collect --source <코드>`). 서버 없이 돌릴 때는 `python -m app.collect --due` 를 cron 으로.
- KIPRIS 는 사업자번호 검색이 없어 출원인 이름이 정확히 같은 것만 가져오고, 처음 찾은 특허고객번호를 저장해 다음부터 그 번호로 찾는다.
- DART 는 회사명으로 후보를 찾고 `company.json` 의 사업자번호가 같은 것을 고유번호로 저장한다. 상장·외부감사 대상만 있다.
- 기업마당 공고는 `NAVIGATOR_ANNOUNCEMENT_KEYWORDS` 가 제목·요약·해시태그에 있는 것만. 공고번호는 `BIZINFO-<공고ID>`, 작성중일 때만 갱신.
- (꺼 둠) 국기원 공지사항은 키 없이 게시판을 읽는다. 제목으로 기업 대상 모집 공고만 고르고(결과·설명회·대학·채용 등 제외) 공고번호는 `KRIT-<게시글 번호>`.
  - 신청기간은 본문의 "신청기간 : ’26. 11. 5.(목) ~ 11. 12.(목)" 같은 줄에서, 본문에 없으면 첨부 글자에서 찾는다.
  - 첨부는 HWP·HWPX·PDF 만 받아 글자를 뽑는다(`app/services/hwp_text.py`). 원본 파일은 저장하지 않는다. zip·xlsx·이미지는 SKIPPED, 배포용 HWP·스캔 PDF 는 UNSUPPORTED.
  - `series_key` 는 제목에서 차수·연도·재공고·연장 표시를 지운 값. 같은 사업의 여러 공고를 묶는다.
  - 평소에는 앞 `KRIT_MAX_PAGES`(3) 쪽만 읽고 이미 받은 공고는 건너뛴다. 처음 채울 때는 `KRIT_MAX_PAGES=61 SOURCE_KRIT=live python -m app.collect --source KRIT` (2021년 6월부터 약 600건, 요청 사이 0.5초라 수십 분 걸림).
  - 게시판에 동시에 여러 요청을 보내면 빈 페이지가 와서 한 건씩 받는다. 상세는 목록에서 받은 쿠키와 Referer 가 있어야 열린다.

### 조건 뽑기 (`app/services/requirement_extract.py`)

- `REQUIREMENT_EXTRACTOR=auto`(기본)는 LLM 자격증명이 있으면 LLM, 없으면 규칙. `rules` 는 외부로 보내는 것 없음.
- 규칙: 신청자격·신청제한·우대 구역을 나눠 기업규모, 휴·폐업, 체납·부도·참여제한, 연구소·인증, 신용등급, 업력, 지역, TRL, 우대 특허·수출만 찾는다. 지원 한도는 "기업당·한도·최대" 줄에서, 총 예산은 뺀다.
- "2. 지원대상: 중소기업 (…)" 처럼 제목과 내용이 한 줄이면 콜론 앞을 제목으로 보고 구역을 정한다. 요구기술은 "요구기술:"·"개발 대상 기술:" 줄만 쉼표로 나눠 뽑는다 ("지원분야"는 컨설팅 분야 같은 것이 섞여 안 씀).
- LLM: 공고문 글자(최대 4만 자)와 조건 코드표를 보내 JSON 으로 받는다. 규칙 형식이 틀리거나 목록에 없는 인증이면 '기타'로 바꾸고 경고. 근거 문장이 공고문에 그대로 없으면 `quote_found=false`.
- 뽑은 것은 후보일 뿐이다. 담당자가 원문과 대조해 저장해야 `origin = AI_EXTRACTED` 로 들어가고, 공개해야 기업 추천·알림에 쓰인다.
- 실제 국기원 공고 19건에 규칙을 돌려 보면 대부분 기업규모·휴폐업·결격사유가 나오고, 방산혁신클러스터 공고는 지역이 나온다. "다음 각 호 중 하나" 같은 조건은 규칙으로 못 뽑으니 '기타'로 직접 넣는다.

- live 연결 부품은 공개 문서의 응답 모양으로 해석을 테스트했지만 실제 키로는 아직 호출해 보지 않았다 (개발 환경에서 외부 API 차단). 키를 받으면 `SOURCE_<코드>=live` 로 한 출처씩 확인한다.

## 등록 규칙

- 진위확인 일치: 저장, "확인됨".
- 불일치(등록부에 있으나 대표자명·개업일 다름): 422, 저장 안 함. 수집 기록은 남김.
- 확인 불가(등록부에 없음, 연결 안 됨): 저장, "미확인".
- 사업자번호당 1개. 중복은 409.
- 기관 DB 에 이미 있는 기업(이메일 없음)은 진위확인 일치일 때만 이어서 등록.
- 이메일 필수.
- 비로그인 API 는 IP 당 분당 `NAVIGATOR_RATE_LIMIT_PER_MINUTE` 회 (프로세스 메모리 기준).

### 회사 정보 화면 열기

- 등록한 사람은 등록 응답의 토큰으로 바로 연다.
- 그 뒤에는 사업자번호 조회 → '회사 정보 입력·수정' → 등록 이메일로 온 6자리 코드. 코드는 해시만 저장, 10분 유효, 1분에 한 번 발송, 새 코드를 받으면 이전 코드는 무효, 5번 틀리면 그 코드는 끝.
- 등록 이메일이 없는 기업(기관 DB 에만 있는 기업)은 409. 담당자가 이메일을 넣어 줘야 한다.
- 로컬 시연은 `NAVIGATOR_DEV_EXPOSE_LINK=true` 면 화면에 코드를 미리 채운다.

## 기업 입력 항목

- 제품(`company_product`)과 보유 기술(`company_technology`, TRL 1~9)은 매칭에서 요구 기술과 비교하는 TECH 벡터로 들어간다. 근거 표시는 "제품"·"보유기술".
- 지원사업 참여 이력(`company_support_history`)은 컨설팅·수출·시험평가처럼 R&D 과제가 아닌 지원사업. R&D 수행 경험 판정에는 넣지 않는다.
- 증빙(`company_evidence`): 원본 파일은 저장하지 않고 뽑은 글자와 값만 둔다. 서버에 OCR 이 없어 사진·스캔본은 UNSUPPORTED, 값은 직접 입력.
  - 알아보는 것: 벤처기업확인서, 기업부설연구소·연구개발전담부서 인정서, 이노비즈·메인비즈, ISO 9001, AS9100, 국방품질경영, 방산업체 지정, 중소기업 확인서, 신용평가 등급확인서(NICE·KED).
  - 뽑은 값은 입력란을 채우기만 한다. 기업이 확인하고 저장하면 인증·등급 행에 `company_evidence_id` 로 연결된다. 다른 회사 증빙 번호는 연결되지 않는다.
  - 신용평가서가 섞이므로 기업 본인과 기관 담당자만 본다.

### 역량 레이더

회사 정보 화면과 담당자 기업 상세에 6축(0~100)으로 보여 주고, 프로필이 있는 전체 기업의 축별 평균을 점선으로 겹친다 (`app/services/company_radar.py`).

| 축 | 계산 |
|----|------|
| 신용 | 가장 최근 신용등급 서열 / 22 (AAA = 100). 등급이 없으면 미입력 |
| 특허 | 등록 20점, 출원 10점 (소멸 제외) |
| 인증 | 유효한 인증 1건 25점 |
| 기술 | 보유 기술 1건 15점(최대 45) + 최고 TRL / 9 × 55 |
| 제품 | 제품 1건 20점, 국방 제품은 20점 더 |
| 사업참여 | 지원사업 성공·완료 25, 선정 15, 신청·탈락 5 / R&D 주관 25, 참여 15 |

모든 축은 100에서 자른다. 매칭 순위에는 쓰지 않는다.

관리 링크: 256비트 랜덤, DB 에는 SHA-256 만 저장, 기본 30일, 재발송 시 이전 링크 폐기.
화면에서는 열자마자 주소창에서 지우고 sessionStorage 에만 둔다.

## D-STATE 성장준비도 진단

영역별 점수는 산정식으로만 계산하고 LLM 을 쓰지 않는다. 같은 입력이면 같은 결과 (`rule_version` `dstate-2026.11`).

### 영역별 산정식

영역 점수는 100 에서 자른다.

| 영역 | 코드 | 산정식 |
|------|------|--------|
| 기술 | TECH | 기본 22 + TRL×7 + 시제품(개발 중 8 / 보유 16) + R&D 인력비율(최대 10) |
| 품질·인증 | QUALITY | 기본 25 + DQMS(준비 35 / 보유 65) + 방산이력(과제 5 / 납품 10) |
| 생산·공급망 | PRODUCTION | 기본 20 + 직원 수(최대 25) + 매출(최대 25) + 시제품(개발 중 9 / 보유 18) |
| 사업화·재무 | BUSINESS | 기본 18 + 업력(최대 22) + 매출(최대 28) + R&D 인력비율(최대 20) |
| 방산진입 | DEFENSE | 기본 12 + 방산이력(과제 28 / 납품 48) + 적용 무기체계(후보 15 / 특정 25) + 수요(협의 12 / 확인 25) |
| 수출 | EXPORT | 기본 10 + 수출경험(민수 35 / 방산 60) + 목표시장(후보 15 / 특정 28) |

### 구간 배점

| 항목 | 적용 | 구간 (이상이면 해당 비율) |
|------|------|------|
| 직원 수 | 생산 (×25) | 100명 100%, 50명 75%, 10명 50%, 1명 20% |
| 매출 | 생산 (×25), 사업화 (×28) | 100억 원 100%, 50억 원 75%, 10억 원 50%, 1원 25% |
| 업력 | 사업화 (×22) | 10년 100%, 7년 75%, 3년 50%, 0년 25% |
| R&D 인력비율 | 기술 (×10), 사업화 (×20) | 20% 100%, 10% 70%, 5% 40%, 0.01% 20% |

- R&D 인력비율 = 연구개발 인력 / 직원 수 (1 을 넘으면 1). 값이 없으면 배점 0.
- 구간 경계는 소관부서 협의 전 잠정값이다.

### 상태유형

위에서부터 먼저 맞는 것으로 정한다.

| 순서 | 코드 | 상태유형 | 조건 |
|------|------|----------|------|
| 1 | EXPORT_EXPAND | 수출 확장기업 | 수출 ≥ 75, 방산진입 ≥ 70 |
| 2 | MASS_PRODUCTION | 양산·공급망 고도화기업 | 품질·인증 ≥ 65, 생산·공급망 ≥ 70, 방산진입 ≥ 60 |
| 3 | DEFENSE_ENTRY | 방산진입 준비기업 | 기술 ≥ 70, 방산진입 < 50 |
| 4 | TECH_TRANSITION | 기술개발·사업화 전환기업 | 기술 ≥ 60, 방산진입 ≥ 45 |
| 5 | FOUNDATION | 기초역량 정비기업 | 그 외 |

### 진단 변수사전

| 코드 | 이름 | 원천 |
|------|------|------|
| TRL | 기술성숙도(TRL) | 보유 기술(TRL) 입력 또는 보완 답변 |
| PROTOTYPE | 시제품 | 보완 답변 |
| RND_STAFF | 연구개발 인력 | 보완 답변 |
| EMPLOYEE_COUNT | 직원 수 | 회사 정보 (DART 확인값 우선) |
| REVENUE | 매출 | 회사 정보 (DART 확인값 우선) |
| BUSINESS_AGE | 업력 | 회사 정보 (국세청 개업일) |
| DQMS | 국방품질경영체제(DQMS) | 인증 목록(국방품질경영체제) 또는 보완 답변 |
| DEFENSE_HISTORY | 방산 참여이력 | 회사 정보(군 납품 실적) 또는 보완 답변 |
| WEAPON_SYSTEM | 적용 무기체계 | 보완 답변 |
| DEMAND | 수요 확인 | 보완 답변 |
| EXPORT_EXPERIENCE | 수출 경험 | 회사 정보(수출 실적) 또는 보완 답변 |
| TARGET_MARKET | 목표 수출시장 | 보완 답변 |

AX 주관부서는 변수 이름·정의·증빙 원천·보완 질문·선택지 이름을 화면에서 고친다 (`PUT /navigator/consult/dstate/variables/{code}`). 코드, 값 유형, 영역, 산정식은 바꾸지 않는다. 고친 사람과 시각이 남고 변경은 감사 로그에 기록된다.

### 변수값 우선순위

- 담당자 입력(STAFF)이 있으면 그 값.
- 단계형(LEVEL): 회사 정보에서 읽은 값과 기업 답변(SELF) 중 높은 단계.
- 숫자형: 회사 정보 값, 없으면 기업 답변.
- 회사 정보 항목(직원 수, 매출, 업력)은 기업 답변으로 고치지 않는다.

### 미확보

확인되지 않은 변수는 값을 추정하지 않고 '미확보'로 둔다. 해당 배점은 0 이다. 미확보 변수 코드는 결과 `missing` 에 나온다.

### 결과 구성

- 종합: 6개 영역 점수의 평균을 반올림.
- 우선 보완영역: 최저 영역 (동점이면 위 표 순서).
- 강점: 50점 이상인 상위 3개 영역.
- 우선 보완과제: 점수가 낮은 3개 영역의 과제.
- 요약문: 템플릿 문장. LLM 을 쓰지 않는다.

### 이력

- 실행(POST) 하면 `company_diagnosis` 에 점수, 상태유형, 최저 영역, 영역별 점수, 입력값 스냅샷(출처 포함), 미확보 목록, 요약문을 저장한다. 행은 고치지 않고 실행마다 새로 쓴다.
- 응답 `previous` 로 직전 진단을 보여 주어 재상담 때 비교한다.
- 저장 없는 조회와 변수값 저장(PUT values)은 이력을 남기지 않는다.

### 외부 연동

DISIS·PMS·DTiMS 기업정보 연계는 미연동이다. 지금은 회사 정보, 기업 답변, 담당자 입력으로 진단한다. 붙일 위치는 아래 '기관 시스템 연동'.

## 값 출처

`company_field_source` 에 출처(SELF / EXTERNAL / INTERNAL / STAFF)와 확인 여부를 남긴다.
자가입력과 외부값이 다르면 둘 다 두고, `v_company_field_compare` 가 확인된 외부값을 우선하고 `differs = true` 로 표시한다.

## 자격요건 형식

| 코드 | 이름 | rule 예 |
|------|------|---------|
| `COMPANY_SIZE` | 기업규모 | `{"allowed":["SME","STARTUP","VENTURE"]}` |
| `BUSINESS_AGE` | 업력 | `{"min_years":3,"max_years":7}` |
| `REQUIRED_CERT` | 필수인증 | `{"any_of":["RND_LAB","RND_DEPT"]}` |
| `MIN_CREDIT_GRADE` | 최저신용등급 | `{"min_grade":"BB-"}` |
| `REGION` | 지역 | `{"allowed":["대전","충남"]}` |
| `TRL` | 기술성숙도 | `{"min":4,"max":7}` |
| `EMPLOYEE_COUNT` | 직원 수 | `{"min":5,"max":300}` |
| `REVENUE` | 매출 | `{"min_krw":0,"max_krw":150000000000}` |
| `BUSINESS_STATUS` | 휴·폐업 | `{"allowed":["ACTIVE"]}` |
| `DEFENSE_COMPANY` | 방산업체 지정 | `{"required":true}` |
| `RND_EXPERIENCE` | R&D 수행 경험 | `{"min_count":1,"role":"LEAD","within_years":5}` |
| `PATENT` | 특허 | `{"min_count":1,"status":"REGISTERED","ipc_prefixes":["H04"]}` |
| `DUPLICATE_SUPPORT` | 중복수혜 제한 | `{"within_years":1}` |
| `NO_DISQUALIFICATION` | 결격사유 없음 | `{"checks":["TAX_DELINQUENT","PROCUREMENT_SANCTIONED"]}` |
| `OTHER` | 기타 | `{}` (description 으로 판단, 항상 보완질문) |

- `NO_DISQUALIFICATION` 의 `checks`: `TAX_DELINQUENT` 체납, `INSOLVENT` 부도·자본잠식, `RND_RESTRICTED` 국가 R&D 참여제한, `PROCUREMENT_SANCTIONED` 부정당제재. 생략하면 앞의 세 개만 본다.
- `PROCUREMENT_SANCTIONED` 는 조달청 미연동이다. 지금은 회사 정보의 `procurement_sanctioned` (기업·담당자 입력) 을 본다. 값이 없으면 보완질문.
- `DUPLICATE_SUPPORT` 의 같은 사업 판단 (하나라도 맞으면 같은 사업):
  - 공고 연결: 지원 이력이 가리키는 공고 id 가 같거나, `series_key` (묶음 키) 가 같다.
  - 같은 사업 코드: 지원 이력의 사업 (`program`) 코드가 공고와 같다.
  - 사업 이름: 공고의 사업 이름이 기업이 입력한 지원사업 이름에 들어 있다.
  - 공고 제목: 기업이 입력한 지원사업 이름이 공고 제목에 들어 있다 (연도·차수 숫자는 빼고, 6자 이상만).
  - 수혜만 센다: `SELECTED`·`COMPLETED`·`SUCCESS` 결과만. 탈락·신청만 한 이력은 수혜가 아니다.
  - 기간: 기준일 (접수 마감일) 연도에서 N년 전 이상. 연도가 없는 이력은 기간 안으로 본다.
  - 지원 이력이 하나도 없으면 "최근 N년 안에 같은 사업에 선정되거나 수행한 적이 없나요?" 보완질문.

인증 코드와 신용등급은 코드표(`code_certification_type`, `code_credit_grade`)에 있는 값만 받는다.

## 판정

| 필수 요건 결과 | 판정 |
|----------------|------|
| UNMET 1개 이상 | 부적격 (INELIGIBLE) |
| UNMET 없음, UNKNOWN 있음 | 정보부족 (NEEDS_INFO) |
| 모두 MET | 적합 (ELIGIBLE) |

- 우대 요건은 판정에 쓰지 않고 PREFERENCE 점수에만 반영.
- 기준일은 접수 마감일 (업력, 인증·신용등급 유효기간).
- 창업·벤처는 중소기업에 포함. 벤처 인증이 있으면 벤처, 개업 7년 이하면 창업으로도 본다.
- R&D 이력 = 기업이 입력했거나 외부에서 확인한 이력. 하나도 없으면 UNKNOWN.
- 직원 수·매출은 확인된 외부값 우선.
- TRL, 기타 요건은 보완질문. 답(`eligibility_answer`)이 있으면 그 값으로 판정하고 "자가 신고"로 표시.
- 신용등급 값은 판정 상세·연계이유에 남기지 않고 LLM 에도 보내지 않는다. 연계이유는 템플릿 문장.

### 점수

순서는 A안: 자격요건 판정(적합 → 확인 필요 → 부적합)으로 먼저 나누고, 같은 판정 안에서는 벡터 관련도 순.
관련도가 같으면 우대 요건 충족 비율, IPC 일치 순으로 정한다. 담당자 화면은 판정별 목록으로 나눠 각각 관련도 순으로 보여 준다.

| 기준 | vector (기본) | weighted (이전) | 계산 |
|------|------|------|------|
| TECH | 0.7 | 0.45 | 요구기술별로 기업 보유기술·제품·특허·R&D·주요사업 중 최대 코사인 유사도, 핵심 요구기술 ×2 가중평균 |
| IPC | - | 0.15 | 요구기술 IPC 와 기업 특허 IPC 4자리 일치 비율 |
| PURPOSE | 0.3 | 0.20 | 공고 요약·사업목적 vs 기업 요약·주요사업 코사인 최댓값 |
| PREFERENCE | - | 0.20 | 우대 요건 충족 비율 |

vector 모드는 비교 대상이 없는 기준을 빼고 남은 가중치로 다시 나눈다 (요구기술이 없는 공고는 PURPOSE 만).
IPC·우대 점수는 계산해서 근거와 동점 처리에 쓴다. `NAVIGATOR_RANKING=weighted` 로 이전 가중합으로 돌릴 수 있다.
weighted 모드는 비교 대상이 없으면 0.5. 정렬 방식·가중치·규칙은 실행마다 `rule_snapshot` 에 저장하고, 오늘 실행 결과를 다시 쓸 때도 같은 방식인지 본다.
테스트는 해시 임베더를 쓰므로 점수 크기는 참고용이다.

### 알림 규칙

- 공고가 PUBLISHED 로 등록되거나 PUBLISHED 로 바뀌면 발송한다. 접수전·접수중 공고만.
- 구독 기업만 판정한다 (`requested_via = SYSTEM` 실행). 이 실행은 담당자 화면의 '마지막 매칭'에 쓰지 않는다.
- 보내는 조건: 적합 (정보부족은 `include_needs_info` 일 때), 총점 ≥ `min_score`, 관심 분야가 비었거나 공고 제목·개요·요구기술에 하나라도 포함.
- 등록 이메일은 등록할 때 기본 설정(전체 분야, 확인 필요 포함, 화면+메일)으로 바로 수신자가 된다. 끄거나 지우는 건 알림 탭에서.
- 수신자: 관리 링크를 받은 주소는 바로 시작. 다른 주소는 그 주소로 확인 메일(3일 유효)을 보내고, 열어야 시작. 기업당 5명.
- 같은 수신자에게 같은 공고는 한 번만. 메일마다 수신 거부 링크(1회용 토큰, 해시만 저장)를 넣는다.
- 수신 거부한 주소는 기업이 켤 수 없고, 확인 메일을 다시 받아 수신자가 열어야 살아난다.
- 메일은 커밋 후 보낸다. 실패하면 FAILED 로 남기고 공고 등록은 그대로 성공. 화면 알림은 남는다.
- 메일에는 판정·총점·연계이유만 넣고 신용등급 값은 넣지 않는다.

### 참여 권유

- 기업이 알림 탭에서 "참여 권유 메일 받기"를 켜야 보낸다 (`company_profile.outreach_consent_at`). 받는 주소는 등록 이메일.
- 담당자는 공고의 마지막 매칭 결과(담당자 실행)에서 적합·확인 필요 기업만 고를 수 있다. 접수중·접수 예정 공고만.
- 같은 공고·기업에는 한 번만 (`outreach_message`). 실패한 것만 다시 보낼 수 있다.
- 메일: 공고명, 접수 기간, 판정과 필수 조건 충족 수, 담당자 메모, 공개 조회 링크, 보낸 사람. 담당자 이메일이 있으면 Reply-To 로 넣는다. 신용등급 값은 넣지 않는다.
- 메일마다 수신 거부 링크(1회용 토큰, 해시만 저장). 누르면 동의가 풀린다.
- 메일은 커밋 후 보낸다. 실패하면 FAILED 로 남고 화면에 표시된다.

### 메일 발송

- `MAILER=mock`(기본)은 보내지 않고 메모리에만 쌓는다. `MAILER=smtp` 면 아래 SMTP 설정으로 보낸다.
- 설정 확인: `cd backend && python -m app.services.mailer 받는주소@example.com`
- Gmail 은 2단계 인증 후 앱 비밀번호를 `SMTP_PASSWORD` 에 넣는다 (`smtp.gmail.com`, 587, starttls). 사내 메일 서버는 담당 부서에 호스트·포트·계정을 받는다.
- 관리 링크 재발송·수신 확인 메일이 실패하면 503 으로 알린다. 등록 완료 메일과 공고 알림·권유 메일은 실패해도 요청은 성공하고 기록만 남긴다.

### 참여할 수 있었던 사업

- 대상: 마감일이 오늘부터 `NAVIGATOR_PAST_YEARS`년(기본 2년) 안인 마감 공고. 회사 개업일 전에 마감된 공고는 뺀다.
- 판정은 각 공고 마감일 기준(업력·인증 유효기간 등)이지만 회사 정보는 지금 값이다. 화면에 "마감 당시와 다를 수 있음"을 적는다.
- 기업에게는 적합(지원할 수 있었음)과 확인 필요만 보여 준다. 순서는 현재 공고와 같은 A안.
- 같은 `series_key`(차수·재공고 묶음)의 접수중·접수 예정 공고가 있으면 "다음 회차"로 붙인다. 국기원 수집 공고는 제목으로 키를 만든다.
- 기업이 지원사업 이력에 그 공고를 연결해 두었으면 "참여함"으로 표시한다.
- 실제 선정 여부는 모른다. 국기원 내부 선정 목록은 받지 않으므로, 확인하려면 공개된 선정결과 글로만 본다.

### 공개 조회

`GET /navigator/companies/{brn}/matches` 는 신용등급·매출 요건의 결과를 `null` 로 가리고, 그 요건을 빼고 판정과 연계이유를 다시 계산한다 (가린 요건 때문에 부적격이라는 사실이 드러나지 않도록). 보완질문은 주지 않는다.

## 자격검토 (상담)

`POST /navigator/consult/companies/{org_id}/eligibility` 가 공고별로 내는 결과 (`services/eligibility_review.py`, 적합도는 `services/fit.py`). 저장하지 않는다. 결과는 상담 참고자료이고, 확정은 담당자가 한다.

### Q1 신청 가능 여부

기존 판정 (필수 요건만 본다) 을 그대로 쓴다.

| 판정 | 화면 표기 |
|------|------|
| ELIGIBLE | 신청 가능 |
| NEEDS_INFO | 확인 필요 |
| INELIGIBLE | 신청 불가 |

### 공고문 점검 항목

| 점검 항목 | 공고문 내용 | 저장 위치 |
|------|------|------|
| 신청자격·신청제한 (필수요건) | 신청자격과 제한 조건 | `announcement_requirement` (`is_mandatory = true`) |
| 평가기준·배점 (적합도) | 평가항목과 배점 | `announcement_eval_item` (`kind`: CAPABILITY·PURPOSE·APPLICATION) |
| 우대 (적합도 가점) | 우대 요건과 가점 | `announcement_requirement.bonus_points` |
| 지원내용·기업부담 (안내) | 지원 한도·기간, 기업 부담 비율 | `announcement.support_amount_krw`, `support_period_months`, `company_burden` |
| 제출서류 (안내) | 서류 이름, 필수 여부 | `announcement.submit_documents` |

### 판정기준 설정

- `ax.review_criteria` (마이그레이션 0010) 에 공고문 점검 항목과 적합도 판정 기준을 버전으로 둔다. 사용 중 버전은 하나.
- 기준값: 역량 충분 경계 (기본 70), 역량 부분 경계 (40), 적합도 상 경계 (70), 중 경계 (50), 부분 충족 비율 (50%).
- 소관부서 협의로 바꾸면 새 버전을 만들고 바로 모든 공고 자격검토에 쓴다. 자격검토 결과의 `fit_rule` 에 적용한 기준과 버전이 나온다.
- 아래 Q2 설명의 숫자는 기본값이다.

### Q2 적합도

| 종류 | 평가 방법 | 충족도 |
|------|------|------|
| 역량 (CAPABILITY) | 연결한 D-STATE 영역 점수의 평균. 70 이상 충분, 40~69 부분, 40 미만 미흡 | 충분·부분·미흡 |
| 사업 목적 (PURPOSE) | 상담 애로사항·관심분야와 공고 목적·개요의 임베딩 관련도 최댓값. 높음·보통·낮음 경계는 `services/levels.py` | 높음 충분, 보통 부분, 낮음 미흡 |
| 신청서 기반 (APPLICATION) | 상담 단계에서는 평가하지 않는다. 배점에서도 뺀다 | - |

- 점수 = Σ(배점 × 충족도) ÷ 평가한 배점 합 × 100 + 우대 가점, 100 에서 자른다. 충족도는 충분 100%, 부분 50%, 미흡 0%. 우대 가점은 충족한 우대 요건의 `bonus_points` 합.
- 등급: 상 70 이상, 중 50~69, 하 50 미만.
- 평가 항목이 없으면 적합도를 내지 않고 '평가 기준 없음'으로 표시한다. 상담 내용이 없으면 사업 목적 항목은 평가하지 않고 배점에서 뺀다.
- AI 판단을 켜면 사업 목적 부합은 LLM 이 상담 내용과 사업 목적·개요를 비교해 정하고 그 이유를 근거로 쓴다. 꺼져 있거나 LLM 이 답하지 않으면 임베딩 관련도를 쓴다.

### 보완 포인트

- 미충족·확인 필요 필수요건 (담당자 확인 질문 포함).
- 부분·미흡 역량 항목을 충분으로 올렸을 때의 적합도와 보완과제 (해당 영역 D-STATE 과제) 상위 2개.

### 근거

- 요건마다 공고문 인용과 쪽 번호 (`source_quote`, `source_page`) 를 붙인다.
- 인용이 없으면 `has_basis = false` 로 표시하고 결과의 `unsupported` 목록에 넣어 담당자가 확인하게 한다.

가상 공고 NAV-2026-107 ('26-1차 방산 중소기업 컨설팅 지원사업(가상)) 은 실제 공고 평가표를 본떠 만들었다. 재무상황 10 (역량 BUSINESS), 기술성 15 (역량 TECH·DEFENSE), 컨설팅 목적성 15 (사업 목적), 수행방안 40 과 기대효과 20 (신청서 기반, 상담 단계 제외), 우대 가점 국방벤처센터 협약 1.5, 방산혁신기업 100 선정 2.

### 운영규정·지침과 공통 참여제한

- `ax.regulation` 은 공통운영규정 (`COMMON`) 과 사업별 운영규정·지침 (`PROGRAM`, 사업 지정). `ax.regulation_article` 은 조문.
- 등록할 때 본문을 `제N조(제목)` 단위로 나눈다. 조문 표시가 없으면 빈 줄 단위 문단으로 나눈다.
- 조문 글에서 참여제한 후보를 찾는다: 체납, 부도·자본잠식·파산·회생, 참여제한, 부정당, 중복 지원·동일 사업 (기간은 'N년', 없으면 1년). 소관부서가 미리보기에서 고쳐 저장한다.
- 공통 참여제한: 공통운영규정과 그 공고 사업의 운영규정에서 참여제한이 지정된 조문을 모든 공고 자격검토의 필수요건으로 더한다. 공고에 같은 결격사유 항목이나 중복수혜 요건이 이미 있으면 더하지 않는다. 더한 요건은 `requirement_id` 가 음수이고, 종류명은 '공통 참여제한', 근거는 조문 (`regulation_ref`) 이다.
- 근거 검색: 공고 제목·필수요건·상담 내용으로 그 사업 규정과 공통운영규정의 조문을 찾는다. 벡터 관련도 0.6 과 낱말 겹침 0.4 로 다시 정렬하고 같은 사업 규정에 0.05 를 더한다. 참여제한 조문은 늘 포함한다. 결과의 `regulations` 에 상위 3건이 나오고, AI 판단을 켜면 근거 자료로 LLM 에 보낸다.
- 조문 벡터는 등록할 때 만들고, SQL 로 넣었거나 임베딩 모델이 바뀐 조문은 처음 검색할 때 만든다.
- 판단기준 확인일: 결과의 `criteria` 에 공고 요건 확인 시각 (`requirements_confirmed_at`), 근거 규정 확인 시각 중 가장 이른 것, 확인 전 규정 이름이 나온다. 조문을 고치면 확인일이 지워진다.

### AI 판단 (근거 인용과 계산 검증)

`AI_JUDGE_MODE` 가 `llm` 이거나 `auto` 이면서 LLM 키가 있을 때만 쓴다. 기본값 `rules` 는 규칙만 쓰고 외부로 보내는 것이 없다.

- 호출 횟수는 ISP 처리구조 기준이다. 상담 업무별 LLM 호출은 진단 0회, 자격요건 1회, 종합 2회 (자격 판단 1 + 결과서 초안 1).
- 자격 판단은 검토 공고를 묶어 LLM 을 한 번 부른다. 앞에서부터 `AI_JUDGE_MAX_ANNOUNCEMENTS` 건을 묶고, 나머지는 규칙 결과. 응답은 공고별로 받고, 응답에 빠진 공고는 규칙 결과를 쓰고 차단 목록에 '응답에 공고 없음'으로 남긴다.
- 상담 실행에서 부른 호출은 `ai_call_log.consultation_id` 로 상담에 묶인다. 호출 기록 화면에서 상담 업무별 호출 수를 기준과 견준다.
- 보내는 것: 요건 목록 (설명·공고 조항), 근거 자료 (요건 조항, 요건 낱말이 겹치는 공고 본문·첨부 문단, 운영규정 조문), 기업정보, 상담 내용. 기업 이름과 사업자번호는 보내지 않는다. 기업정보 (규모·개업일·소재지·인원·매출·결격사유·인증·지원 이력·과제·진단 변수) 는 외부 LLM 제공자에게 간다. 운영에서는 기관 내부 LLM 을 쓰는 것을 전제로 한다.
- 근거 없는 판단 차단: 판단마다 인용문을 받는다. 인용문이 근거 자료나 기업정보에 그대로 없으면 그 판단은 버리고 규칙 결과를 쓴다.
- 계산 검증: 업력·규모·인원·매출·등급·이력처럼 규칙이 값으로 판정한 요건은 규칙 결과를 쓴다. LLM 결과가 다르면 차단 목록에 남긴다. 규칙이 값이 없어 확인 필요로 둔 요건은 LLM 이 충족이라 해도 확인 필요로 둔다.
- LLM 판단을 쓰는 요건은 서술형 요건 (`OTHER`) 뿐이다.
- 요건마다 `judged_by` (`RULE` 규칙, `LLM` 근거 인용 판단, `CALC` 계산 검증), `ai_reason`, `ai_quote` 를 붙인다. 공고 결과의 `ai` 에 상태 (`OK`, `PARTIAL` 일부 차단, `CACHED`, `FALLBACK` 규칙 대체), 모델, 프롬프트 버전, 차단 목록이 나온다. 신청 가능 여부는 합친 결과로 다시 센다.
- 같은 입력·같은 프롬프트 버전이면 `AI_CACHE_HOURS` 안의 결과를 다시 쓴다.

### 프롬프트 관리와 호출 기록

- `ax.prompt_template`: `system_text` 는 역할과 출력 형식, `guide_text` 는 담당 부서가 고치는 판단 지침·문장 규칙. 고치면 새 버전을 만들고 이전 버전은 남는다. 사용 중인 버전은 하나.
- `ax.ai_call_log`: 호출마다 목적, 기업, 공고, 프롬프트 버전, 모델, 입력 근거 목록 (출처·길이), 출력, 상태, 차단 사유, 응답 시간, 실행자를 남긴다. 입력 원문은 남기지 않는다.

## 성장경로 (상담)

`POST /navigator/consult/companies/{org_id}/route` 가 내는 결과 (`services/route.py`). 기업의 상태유형으로 현재 단계를 정하고, 그 단계부터 마지막 단계까지 지원사업을 잇는다. 저장하지 않는다. 결과는 상담 참고자료이고, 확정은 담당자가 한다.

### 성장단계

| 단계 | 목표 | 단계 근거 영역 (`growth_stage.areas`) |
|------|------|------|
| 방산진입 단계 (`ENTRY`) | 방산 수요 확보와 진입 기반 마련 | DEFENSE, QUALITY |
| 기술개발 단계 (`TECH_DEV`) | 보유기술의 군 수요 기반 사업화 | TECH, BUSINESS |
| 양산·수출 단계 (`SCALE`) | 양산 실적 기반 해외시장 진출 | PRODUCTION, EXPORT |

### 현재 단계 결정

D-STATE 상태유형으로 정한다.

| 상태유형 | 현재 단계 |
|------|------|
| 기초역량 정비 (`FOUNDATION`), 방산진입 준비기업 (`DEFENSE_ENTRY`) | 방산진입 |
| 기술개발·사업화 전환기업 (`TECH_TRANSITION`) | 기술개발 |
| 양산·공급망 고도화기업 (`MASS_PRODUCTION`), 수출 확장기업 (`EXPORT_EXPAND`) | 양산·수출 |

- 경로는 현재 단계부터 마지막 단계까지 잇는다. 첫 단계가 단기, 다음이 중기, 마지막이 장기다.
- 양산·수출 단계 기업은 남은 단계가 하나뿐이라 단기만 나온다.

### 연계 기준표

사업마다 `program_route` 에 한 줄을 둔다. 담당자가 `PUT /navigator/consult/route/programs/{program_id}` 로 입력하고, `GET /navigator/consult/route/rules` 로 본다.

| 항목 | 뜻 |
|------|------|
| `stage_code` | 성장단계 (`ENTRY`, `TECH_DEV`, `SCALE`) |
| `next_program_ids` | 다음 연계 사업 ID 목록. 자기 자신은 넣을 수 없다 |
| `entry_condition` | 진입조건 문장. 화면과 요약에 그대로 쓴다 |
| `entry_min_scores` | 영역별 최소 점수 (0~100). 예 `{"DEFENSE": 40}`. 미달이면 준비상태가 내려간다 |
| `prep_tasks` | 준비과제 목록 (최대 10개) |
| `expected_output` | 예상 산출물 |
| `repeatable` | `true` 면 이미 수혜한 사업도 다시 추천한다 |
| `sort_order` | 같은 단계 안의 순서. 작은 값이 먼저 |

### 추천 규칙

- 단계마다 최대 2개를 추천한다. 나머지는 따로 보여 준다.
- 정렬은 준비상태 (즉시 신청, 보완 후 신청, 진입조건 준비) 순, 다음은 적합도 점수 높은 순, 다음은 `sort_order` 순이다.
- 근거 공고가 없는 사업은 추천하지 않는다. 사유는 "근거 공고 없음 (공고 등록 후 추천)"이다. 근거 공고는 접수중·접수전 공고 중 판정이 가장 나은 것이고, 없으면 가장 최근 공개 공고다.
- 이미 수혜한 사업은 `repeatable` 이 `false` 면 미추천한다. 지원 이력의 사업 ID 가 같거나, 사업명이 서로 포함 관계이면 같은 사업으로 본다 (4자 이상).
- 단기 단계에서 신청 불가 공고가 있으면 미추천한다. 사유는 미충족 필수요건을 적는다. 보완 방법은 그 요건을 확인하는 담당자 질문으로 준다.
- 중기·장기 단계에서는 신청 불가여도 추천하고, 준비상태를 진입조건 준비로 둔다.

### 준비상태

| 상태 | 기준 |
|------|------|
| 즉시 신청 | 단기 단계. 공고 판정이 신청 가능이고 진입 점수를 모두 충족 |
| 보완 후 신청 | 단기 단계. 판정이 확인 필요이거나, 신청 가능이어도 진입 점수가 미달 |
| 진입조건 준비 | 중기·장기 단계, 또는 단기 단계인데 검토할 접수중·접수전 공고가 없음 |

진입 점수 미달 영역은 결과의 `entry_unmet` 에 기업 점수와 기준 점수로 붙는다.

### 유사 기업 근거

- 기준은 D-STATE 6개 영역 점수의 거리 (유클리드)다. 점수가 가까운 기업 최대 12곳을 본다. 자기 회사는 뺀다.
- 참여 비율: 유사 기업 중 이 사업에 참여한 곳 수 ÷ 비교한 곳 수. 단계 근거 문장은 첫 번째 추천 사업 기준이다.
- 평균 간격: 이 사업에 참여한 유사 기업이 이전 단계 추천 사업에도 참여했다면, 두 참여 연도 차이의 평균이다. 2단계 이후 근거 문장에만 쓴다.
- 지원 이력은 참여·수혜로 기록된 건만 쓴다.

### 경로 요약

요약은 템플릿 문장이다. 강점 영역이 있으면 앞에 "○○ 강점(점수)을 바탕으로"를 붙이고, 단계마다 "단기에는 사업명 참여로 단계 목표"를 이어 붙인다. 추천 사업이 하나도 없으면 "추천할 경로가 없음. 사업 연계 기준과 공고 등록이 필요함."이 나온다.

### 결과 저장과 안내

- 경로 결과는 저장하지 않는다. 상담할 때마다 다시 계산한다.
- 모든 응답에 안내 문구를 붙인다. "추천 경로는 상담 참고자료이며 사업 선정·지원을 보장하지 않습니다."

가상 시드 `seeds/navigator_route.sql` 은 `navigator_consult.sql` 다음에 실행한다. 사업 3개를 더한다 (국방벤처 혁신기술 지원 `P-INNOV`, 방산 중소수출길 지원 `P-EXPORT`, 방산전시회 참가 지원 `P-EXPO`). 세 사업에 근거 공고 1건씩 (NAV-2027-108, NAV-2026-109, NAV-2025-110) 을 넣고, 단계별 연계 기준 8건 (방산진입 2, 기술개발 4, 양산·수출 2) 과 유사 사례 지원 이력 4건 (102 누리 3건, 103 새봄 1건) 을 넣는다. 시드는 `program_route` 를 전부 지우고 다시 넣으므로, 담당자가 입력한 연계 기준도 함께 사라진다. 운영 DB 에서는 돌리지 않는다.

시드 `seeds/navigator_regulation.sql` 은 그다음에 실행한다. 국가법령정보센터에 공개된 방위사업청훈령 제970호 「방위산업 진입을 위한 지원사업 공통운영규정」(2026.6.25 전부개정) 조문을 원문 그대로 넣는다. 공통운영규정(제1·8·9·10조, 확인된 상태)과 제4장 제1절 방산 중소기업 컨설팅 지원사업(제11~14조, P-CONSULT, 확인 전 상태) 두 건. 참여제한 항목은 조문에 적힌 것만: 제9조 체납·채무불이행·유사 지원금 수혜(중복지원 1년), 제10조 부도·자본잠식, 제12조 동일 과제 연속 지원 제한(1년). 규정마다 발행 기관(issuer)·문서 번호(doc_no)·게시일(published_on)·원문 주소(source_url)를 저장하고 규정 화면과 자격검토 근거에 '출처'로 보인다 (마이그레이션 0012). 예전 가상 규정 2건은 지운다.

## 상담 이력과 상담결과서

상담 한 번이 `ax.consultation` 한 줄이다 (`services/consultation.py`, 스키마 `db/migrations/0006_consultation.sql`). 상담 요청은 `ax.consult_request` 에 둔다. 결과서는 상담 참고자료이고, 최종 판단과 확정은 기업지원 담당자가 한다.

### 흐름

1. 기업이 관리 링크로 상담 요청을 남긴다. 담당자가 전화나 방문 요청을 대신 등록할 수도 있다. 요청은 `REQUESTED` 로 시작한다.
2. 담당자가 상담을 실행한다. 진단을 저장하고, 과업에 따라 자격요건 검토와 성장경로를 더한다. 요청에서 실행하면 요청은 `IN_PROGRESS` 가 된다.
3. 결과서 초안이 만들어진다. 항목은 7개다: 기업 개요, 성장준비도 진단, 지원사업 검토 결과, 추천 성장경로, 보완 요청 사항, 담당자 의견, 유의사항.
4. 담당자가 문장을 고치고, 공고별 판정을 바꾸고, 의견을 남긴다. 판정을 바꾸면 사유를 꼭 적는다.
5. 담당자가 확정한다. 요청은 `DONE` 이 된다. 확정한 상담은 고칠 수 없다. 다시 고쳐야 하면 새로 상담한다.
6. 기업 화면에 확정한 상담이 보인다. 확정할 때 `notify` 를 켜면 등록 이메일로 안내 메일을 보낸다. 이메일이 없으면 보내지 않고 사유를 응답에 남긴다.
7. 같은 기업을 다시 상담하면 직전 상담과 비교한다. 영역 점수 변화, 총점, 상태유형, 판정이 바뀐 공고를 보여 준다.
8. 담당자와 AX 주관부서가 이력을 점검한다. 판정을 바꾼 상담, 결과서를 고친 상담, 의견이 남은 상담을 모아 기준 보정에 쓴다 (`GET /navigator/consult/review-log`).

### 역할

기업지원 담당자는 `STAFF` 역할이다.

| 단계 | 담당 | 내용 |
|------|------|------|
| 상담 요청 | 기업 | 관리 링크로 애로사항과 관심 사업을 남긴다. 기업지원 담당자가 대신 등록할 수도 있다 |
| 진단·판정·경로·초안 작성 | 시스템 | 참고자료로 만든다. 결과서 문장은 템플릿이다 |
| 결과 검토·수정·확정 | 기업지원 담당자 | 문장과 판정을 고치고 의견을 남긴 뒤 확정한다 |
| 결과 안내 수신 | 기업 | 확정한 상담만 본다. 이메일 안내는 선택이다 |
| 상담이력 기록 | 시스템 | 실행자, 확정자, 시각을 남긴다. 변경은 감사 로그에도 기록한다 |
| 이력 점검·기준 보정 | 기업지원 담당자, AX 주관부서 | 수정 사례를 모아 진단 기준과 판정 기준을 고친다 |

### 보완자료

- 담당자는 상담 중 기업에게 받은 인증서·수출실적·보유기술 자료를 올린다. 기업이 관리 링크로 올리는 증빙과 같은 표 (`company_evidence`) 에 두고, 올린 담당자 (`uploaded_by`) 와 상담 (`consultation_id`) 을 남긴다.
- PDF·HWP·HWPX 는 글자를 읽어 인증 종류·번호·날짜·등급을 찾는다. 원본 파일은 두지 않는다. 찾은 값은 자동으로 반영하지 않고 담당자가 진단 변수나 회사 정보에 넣는다.
- 기업이 올린 증빙은 담당자가 지울 수 없다.

### 결과서 규칙

- `draft` 는 처음 만든 초안을 그대로 남긴다. `report` 는 담당자가 고친 본이다. 두 값이 다른 항목은 `edited_sections` 에 나온다.
- 판정 수정 `overrides` 는 공고마다 원래 판정 `from`, 바뀐 판정 `verdict`, 사유 `reason` 을 남긴다. 사유는 필수다. 이번 상담에서 검토한 공고만 바꿀 수 있다. 원래 판정과 같게 바꾸면 기록하지 않는다.
- `PUT` 에 `overrides` 를 주면 목록을 통째로 바꾼다. `report` 는 보낸 항목만 바꾸고, 빠진 항목은 그대로 둔다.
- 확정은 되돌릴 수 없다. 확정한 상담을 다시 고치거나 다시 확정하면 409 를 준다.
- 결과서 초안은 템플릿 문장이다. 점수, 공고 건수, 단계 이름 등을 끼워 넣는다.
- 종합 상담(C)에서 AI 판단을 켜면 LLM 이 기업 개요·진단·검토 결과·성장경로·보완 요청 문장을 다듬는다. 진단(A)·자격요건(B) 상담은 템플릿 문장 그대로다. 기업 이름은 `[기업]` 으로 바꿔 보낸다. 다듬은 문장에 초안에 없는 숫자가 있거나 선정·지원을 약속하는 표현이 있으면 그 항목은 템플릿 문장을 쓰고 차단 사유를 호출 기록에 남긴다. 담당자 의견과 유의사항은 보내지 않는다.
- 항목마다 `drafted_by` (`LLM`, `TEMPLATE`) 가 붙는다.

### 기업 화면

- 확정한 상담만 보인다. 최근 10건까지다.
- 신청 불가로 판정한 공고는 안내하지 않는다. 나머지 공고는 신청 가능 여부와 적합도 등급만 보인다. 점수는 보이지 않는다.
- 보완 포인트는 공고마다 3개까지 보인다.
- 결과서는 담당자가 확정한 문장 그대로다. 비어 있는 항목은 뺀다.
- 기업은 자기 상담 요청 목록도 함께 본다.
- 상담 결과마다 PDF 로 내려받는다 (`GET /navigator/manage/consultations/{cid}/report.pdf`, 관리 링크).

### 결과서 파일

- PDF 로 내려받는다 (`services/report_pdf.py`). 화면과 같은 데이터로 만들어 내용이 같다.
- 담당자 판본: 상담결과서 화면의 제목, 과업·작성·확정 정보와 상태, 상담 내용, 결과서 7개 항목. 저장한 결과서로 만든다. 화면에서 고친 뒤 저장하지 않았으면 내려받기 버튼이 막힌다. 점수는 화면처럼 병기한다.
- 기업 판본: 기업 화면의 상담 결과 그대로. 결과서 항목(점수 뺌), 검토한 지원사업 표, 성장 경로. 확정한 상담만 받는다.
- 판정 수정·담당자 의견(이력 점검용)·직전 상담 비교는 업무 기록이라 파일에 넣지 않는다.
- 한글 글꼴은 `REPORT_FONT_PATH` (TTF), 없으면 나눔고딕 (`fonts-nanum`), 맑은 고딕, 애플고딕 순으로 찾아 파일에 넣는다. 다 없으면 PDF 기본 한글 글꼴(HYGothic)을 쓰고 뷰어 글꼴로 보인다. 시연 이미지는 `fonts-nanum` 을 설치한다.
- 한글(HWP·HWPX) 파일은 만들지 않는다.

## 화면

| 주소 | 대상 | 내용 |
|------|------|------|
| `/navigator` | 기업 | 사업자번호 조회 → 공개 정보, 추천 공고, 관리 링크 받기 |
| `/navigator/register` | 기업 | 신규 등록 |
| `/navigator/manage#t=…` | 기업 (관리 링크) | 탭: 지원 가능 공고 / 참여할 수 있었던 사업 / 알림 / 회사 정보(맨 위 역량 레이더). 저장하면 재판정 |
| `/navigator/subscriptions/confirm#t=…`, `/navigator/unsubscribe#t=…`, `/navigator/outreach/optout#t=…` | 메일 수신자 | 수신 확인, 알림 수신 거부, 참여 권유 수신 거부 |
| `/staff/announcements` | 담당자 (메뉴 "공고 등록·조건 확인") | 확인 전 / 확인 완료 공고 → 왼쪽 원문(본문·첨부 글자), 오른쪽 조건 뽑기 → 접수기간·지원 한도·조건·요구기술 고치기 → 확인 저장 또는 공개. 공고문 붙여넣기 등록 |
| `/staff/navigator` | 담당자 (메뉴 "공고별 적합 기업") | 공고 목록 → 마지막 매칭 결과(적합 / 정보부족 / 부적격 목록을 따로 총점 순, 부적격은 접힘) → 다시 매칭, 기업 프로필, 참여 권유(동의 기업 선택·메모·보낸 기록), 구독 기업 알림 현황 |
| `/staff/sources` | 담당자 (메뉴 "외부 수집") | API 로 연결되는 출처만: 출처별 모드·주기·마지막 결과·다음 자동 수집 (실행 기록은 화면에 없고 `GET /navigator/sources/jobs`) |

외부 확인값 등 기업이 고칠 수 없는 항목은 "(수정 불가)"로 표시한다. 특허는 기업이 직접 고치지 않고 KIPRIS 수집으로 들어온다.

## 테스트 데이터

사업자번호는 모두 가상(999-)이다. 관리 링크는 시드에 넣지 않으므로 `access-link` API 로 받는다.

| ID | 사업자번호 | 기업 | 비고 |
|----|-----------|------|------|
| 101 | 999-81-00015 | (가상)한빛전자통신 | 전술통신, 대전, 중소. 확인됨, R&D 이력 1건은 기관 확인 |
| 102 | 999-82-00026 | (가상)누리복합소재 | 복합소재, 경남, 중견. 방산업체, 매출 자가입력 1,240억 vs DART(mock) 1,198억 |
| 103 | 999-83-00038 | (가상)새봄비전AI | 영상 AI, 경기, 창업. 미확인, 신용등급 자가입력, R&D 이력 없음 |

판정 결과 (`tests/test_navigator_matching.py` 에서 양방향 확인):

| 공고 | 한빛 | 누리 | 새봄 |
|------|------|------|------|
| 101 전술통신 부품국산화 (접수중) | 적합 | 부적격 (중견) | 부적격 (연구소) |
| 102 경량 방탄 복합소재 (접수중) | 부적격 (품질인증) | 적합 | 부적격 (업력·품질인증·신용) |
| 103 AI 영상 표적탐지 (접수중) | 부적격 (업력) | 부적격 (규모·업력) | 정보부족 (TRL), TRL 7 답하면 적합 |
| 104 강원 국방벤처 (접수전) | 부적격 | 부적격 | 부적격 |
| 105 하반기 국방 R&D (마감) | 정보부족 (보안측정) | 정보부족 (보안측정) | 정보부족 (주관 이력·휴폐업·보안측정) |

`seeds/navigator_past_announcements.sql` 은 시연용으로 106(101 의 이전 회차, 2025-12-15 마감, 요건 같음)을 넣고 101 과 같은 `series_key` 로 묶는다. 한빛의 "참여할 수 있었던 사업"에 106 이 적합으로, 다음 회차로 101 이 나온다.

`seeds/navigator_consult.sql` 은 상담용 가상 데이터다 (`navigator_companies.sql` 다음에 실행). 진단 보완 답변, 공고 `NAV-2026-107` (방산 중소기업 컨설팅, 가상), 상담 요청 2건을 넣는다. 요청은 101 한빛이 군 수요처를 찾는 법과 품질인증 준비를 묻는 것, 103 새봄이 방산 분야에서 지금 신청할 수 있는 사업을 묻는 것이다. 둘 다 기업이 관리 링크로 남긴 요청이다 (`origin` SELF). 실행하면 101부터 103까지 기업의 상담 요청을 지우고 다시 넣는다. 상담 이력(`consultation`)은 지우지 않는다. 연결이 끊긴 이력은 요청 없이 남는다.

## 설정

| 이름 | 기본값 | 설명 |
|------|--------|------|
| `SOURCE_NTS_BIZ`, `SOURCE_KIPRIS`, `SOURCE_DART`, `SOURCE_BIZINFO` | `mock` | `live` 면 실제 API. 키가 없으면 수집은 FAILED, 등록 진위확인은 미확인 |
| `NTS_SERVICE_KEY` | - | 공공데이터포털 국세청 사업자등록정보 (일반 인증키) |
| `KIPRIS_ACCESS_KEY` | - | KIPRIS Plus |
| `DART_API_KEY` | - | OpenDART |
| `BIZINFO_API_KEY` | - | 기업마당 |
| `SOURCE_KRIT` | `mock` | `live` 면 국기원 공지사항을 직접 읽음 (키 불필요). 출처를 꺼 둬서 다시 켜기 전에는 안 씀 |
| `KRIT_MAX_PAGES` | `3` | 한 번에 읽을 쪽 수 (쪽당 10건). 처음 채울 때 61 |
| `KRIT_REQUEST_DELAY_S` | `0.5` | 국기원 요청 사이 대기 |
| `COLLECT_AUTO_MINUTES` | `60` | 서버가 몇 분마다 주기가 된 출처를 수집할지. 0 이면 자동 수집 끔 |
| `NAVIGATOR_PAST_YEARS` | `2` | 참여할 수 있었던 사업에서 볼 마감 공고 기간(년) |
| `NAVIGATOR_FIT_HIGH`, `NAVIGATOR_FIT_MID` | 임베더별 (hash .45/.25, bge-m3 .60/.53) | 관련도 높음·보통 경계. 화면은 `GET /navigator/fit-levels` 로 받음 |
| `NAVIGATOR_RANKING` | `vector` | 같은 판정 안의 순서. `vector` = 벡터 관련도(A안), `weighted` = 이전 가중합 |
| `REQUIREMENT_EXTRACTOR` | `auto` | 공고 조건 뽑기. `auto` 는 LLM 키가 있으면 LLM (`LLM_PROVIDER`·`LLM_MODEL` 따름), `rules` 는 규칙만 |
| `AI_JUDGE_MODE` | `rules` | 자격 판단·결과서 문장의 LLM 사용. `llm` 사용, `auto` 는 LLM 키가 있으면 사용, `rules` 는 규칙·템플릿만 (외부로 보내는 것 없음) |
| `AI_JUDGE_MAX_ANNOUNCEMENTS` | `8` | 자격 판단 한 번(LLM 1회)에 묶어 보내는 공고 수 |
| `AI_CACHE_HOURS` | `24` | 같은 입력 결과를 다시 쓰는 시간. 0 이면 캐시 안 씀 |
| `REPORT_FONT_PATH` | (빈 값) | 상담결과서 PDF 한글 글꼴 TTF 경로. 비우면 나눔고딕·맑은 고딕·애플고딕 순으로 찾음 |
| `NAVIGATOR_ANNOUNCEMENT_KEYWORDS` | `국방,방산,방위산업,방위사업,무기체계,군수` | 외부 공고 거르기 (쉼표). "방위"만 쓰면 "주방위생" 같은 공고가 걸림 |
| `MAILER` | `mock` | mock 은 발송 없이 로그만 (본문은 DEBUG 로그), smtp 는 실제 발송 |
| `SMTP_HOST`, `SMTP_PORT` | -, `587` | SMTP 서버 |
| `SMTP_USER`, `SMTP_PASSWORD` | - | 로그인 계정. 비우면 로그인 없이 보냄 |
| `SMTP_FROM`, `SMTP_FROM_NAME` | `SMTP_USER`, `Navigator` | 보내는 주소·이름 |
| `SMTP_SECURITY` | `starttls` | `starttls`(587) / `ssl`(465) / `none` |
| `SMTP_TIMEOUT_S` | `15` | 연결 제한 시간 |
| `NAVIGATOR_PUBLIC_BASE_URL` | `http://localhost:5173` | 관리 링크 주소 |
| `NAVIGATOR_LINK_TTL_DAYS` | `30` | 관리 링크 유효기간 |
| `NAVIGATOR_RATE_LIMIT_PER_MINUTE` | `60` | 비로그인 API 제한 |
| `NAVIGATOR_DEV_EXPOSE_LINK` | `false` | `true` 면 응답에 관리 링크 포함. 로컬 전용 |

## 로컬 실행

```bash
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/navigator
./scripts/migrate.sh
for f in base navigator_companies navigator_announcements navigator_past_announcements navigator_consult navigator_route navigator_regulation; do
  psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f seeds/$f.sql
done
(cd backend && NAVIGATOR_DEV_EXPOSE_LINK=true uvicorn app.main:app --reload --port 8000) &
(cd frontend && npm install && npm run dev)
```

API 확인:

```bash
curl -s localhost:8000/navigator/companies/999-83-00038/matches | jq '.recommendations[] | {announcement_title, verdict_label}'
T=$(curl -s -X POST localhost:8000/navigator/companies/999-83-00038/access-link | jq -r '.dev_management_link | sub(".*#t=";"")')
curl -s localhost:8000/navigator/manage/questions -H "X-Manage-Token: $T" | jq '.questions'
curl -s -X POST localhost:8000/navigator/matching/announcements/101 -H 'X-User-Id: 1' \
  | jq '.recommendations[] | {rank, company_name, verdict_label, total_score}'
```

외부 수집 (mock):

```bash
(cd backend && python -m app.collect --source KIPRIS)   # 또는 --due
curl -s localhost:8000/navigator/sources -H 'X-User-Id: 1' | jq '.[] | {code, mode, last_status, last_result}'
```

화면 확인:

1. http://localhost:5173/navigator 에서 "(가상)새봄비전AI" 조회
2. "회사 정보 입력·수정" → (관리 탭 회사 정보 "자동 채우기") → 확인 필요 공고 카드에서 TRL 7 저장 → 103 공고가 적합으로 바뀜
3. 알림 탭 → 추가 → 저장 (등록 이메일은 바로 '받는 중'). 다른 주소를 추가하면 "[DEV] 확인 링크 열기"
4. 공고를 PUBLISHED 로 등록하면 (예: 아래) 알림 탭에 새 공고가 뜬다
5. http://localhost:5173/login 에서 기관 담당자로 로그인 → "공고별 적합 기업" → 공고 선택 → 매칭 실행, 아래 '구독 기업 알림'
6. 서버를 켜고 30초쯤 뒤 "외부 수집" → KIPRIS 자동 수집 성공 → 한빛 특허 3건이 외부 확인으로 바뀜

```bash
curl -s -X POST localhost:8000/navigator/announcements -H 'X-User-Id: 1' -H 'Content-Type: application/json' -d '{
  "announcement_no":"LOCAL-001","title":"전술 데이터링크 모뎀 국산화","agency_name":"(가상)기관",
  "receipt_start":"2026-11-01","receipt_end":"2026-12-31","summary":"전술 데이터링크 통신 모뎀 부품 국산화",
  "requirements":[{"req_type_code":"COMPANY_SIZE","rule":{"allowed":["SME","STARTUP","VENTURE"]},"description":"중소기업"}],
  "tech_needs":[{"tech_name":"전술 데이터링크 통신 모뎀","ipc_codes":["H04B"]}]}'
```

## 기관 시스템 연동

DISIS·PMS·DTiMS·조달청·SSO 는 기관 내부망이나 기관 계약으로만 접근할 수 있어 PoC 에서는 붙이지 않았다. 기관에 설치할 때 기관 쪽 시스템 접근 권한으로 아래 자리에 어댑터를 붙인다. 화면·판정 코드는 바꾸지 않는다. 어댑터가 넣은 값은 출처 `INTERNAL`(기관 시스템)·확인됨으로 남긴다 ('값 출처').

| 연동 대상 | 받을 정보 | 붙일 위치 | 필요한 것 |
|-----------|-----------|-----------|-----------|
| DISIS | 업체 등록 여부, 품목·납품 실적 | 연결 부품 `services/external/disis.py` (`base.py` 형식, `record_fetch` 로 원본 저장) → `collector.py` 의 출처 목록에 추가 → `company_product`·`company_field_source`. D-STATE 는 `dstate.load_input` 에서 `DEFENSE_HISTORY`(군 납품) 값으로 쓴다 | 기관 내부망 접속, 조회 계정·API 또는 DB 뷰, 사업자번호로 찾는 방법 |
| PMS | 국방 R&D 과제 수행 이력, 결과 | 연결 부품 `services/external/pms.py` → `company_rnd_history` (origin EXTERNAL). 역량 레이더(`company_radar.py`)와 매칭 근거·후보 검색(`navigator_matching.py`, `navigator_embedding.py`) 이 이 표를 읽는다 | 과제 DB 조회 권한, 수행기관 사업자번호 매핑 |
| DTiMS | 지원사업 참여·지원 이력 | 연결 부품 `services/external/dtims.py` → `company_support_history`. 중복지원 판정(`eligibility.py` `DUPLICATE_SUPPORT`), 성장경로(`route.py`), 매칭(`navigator_matching.py`) 이 이 표를 읽는다 | 지원 이력 조회 권한, 사업 코드 ↔ `ax.program` 매핑표 |
| 조달청 부정당제재 | 제재 여부·기간 | 연결 부품 `services/external/pps.py` → `company_profile.procurement_sanctioned` (`record_field` 로 출처 EXTERNAL). 판정 `PROCUREMENT_SANCTIONED` 가 이 값을 읽는다 | 공공데이터포털 조달청 제재 API 키 또는 기관 계약 |
| SSO (기관 로그인) | 담당자 신원·부서 | `backend/app/auth.py` 의 `get_current_user` 하나만 교체 (지금은 `X-User-Id` 헤더). SSO 토큰을 검증해 `ax.app_user` 의 사용자 ID 로 바꿔 넘기면 역할·열람 권한은 그대로 동작 | 기관 SSO 연동 규격(SAML·OIDC 등), 사번 ↔ `app_user` 매핑, nginx 앞단 설정 |

- 새 출처는 `ax.external_source` 에 행을 넣고 `is_active` 로 켜고 끈다. 수집 기록·실패 처리·주기 실행은 기존 외부 수집과 같다.
- 서비스 안내 화면의 연동 상태 목록은 `services/governance.py` 의 `integrations` 에서 고친다.

## 미구현

- 실제 LLM 키로 조건 뽑기 정확도 측정 (지금은 규칙으로만 실공고 확인)
- 실제 키로 live 연결 확인 (국세청 → KIPRIS → DART → 기업마당 순서)
- 나라장터·방사청 공고, NICE·KED 신용등급, NTIS 과제 연결 부품
- 등록할 때 이메일 소유 확인 (지금은 등록한 사람이 넣은 주소를 그대로 믿음. 국세청 진위확인으로만 거름)
- 알림 발송을 큐로 분리 (지금은 공고 등록 요청 안에서 처리)
- 사진·스캔 증빙 OCR (지금은 PDF·한글 파일 글자만 읽음)
- 실제 공고·기업 데이터로 관련도 경계와 TECH·PURPOSE 비율 다시 맞추기 (bge-m3 경계는 합성 100쌍 기준)
- 조달청 부정당제재 정보 연동 (미연동, 지금은 회사 정보 입력)
- DISIS 기업·품목정보 연계 (미연동)
- PMS·DTiMS 과제수행·지원이력 연계 (미연동)
- SSO 로그인 (미연동, 지금은 담당자 선택)
- 평가표 자동 추출 (지금은 담당자가 확인 화면에서 입력)
- LLM 추천 사유 문장 생성 (지금은 템플릿)
- 실제 LLM 으로 자격 판단 정확도 측정 (지금은 가짜 LLM 으로 검증 규칙만 시험)
- 실제 사업 연계 기준표는 기관 확인 후 입력
- 결과서 한글(HWP·HWPX) 파일 (지금은 PDF)

## 공고문 평가표 뽑기 · 적합도 근거 (2026-12)

- 조건 뽑기(규칙)는 공고문 평가표에서 평가항목·배점도 뽑는다 (`requirement_extract.extract_eval_items`). '평가표·평가항목·배점' 머리 뒤의 '(NN점)' 을 찾아 항목 이름을 고르고, 이름·지표 낱말로 역량(D-STATE 영역)·사업 목적·신청서 기반을 나눈다. 배점 합이 100 이 아니면 경고. 확인 화면에서 고쳐 저장한다.
- 평가항목이 없으면 적합도는 '평가 기준 없음'이고 `fit.no_grade_reason` 에 이유 한 줄 (배점표 없음 / 신청서 기반 항목만 있음).
- 사업 목적 항목은 상담 내용이 없으면 기업 정보(주요 제품·보유 기술·유효한 인증)와 공고 목적을 의미 비교한다. 근거 문구는 "상담 내용 없음, 기업 정보 기준: ...", `purpose_basis` = COMPANY.
