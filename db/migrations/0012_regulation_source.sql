-- 운영규정 출처: 발행 기관, 문서 번호(훈령 번호 등), 게시일(발령일). 원문 주소는 source_url
SET search_path = ax, public;

ALTER TABLE ax.regulation
    ADD COLUMN issuer       text CHECK (issuer IS NULL OR length(issuer) <= 100),
    ADD COLUMN doc_no       text CHECK (doc_no IS NULL OR length(doc_no) <= 100),
    ADD COLUMN published_on date;

COMMENT ON COLUMN ax.regulation.issuer IS '발행 기관 (예: 방위사업청)';
COMMENT ON COLUMN ax.regulation.doc_no IS '문서 번호 (예: 방위사업청훈령 제970호)';
COMMENT ON COLUMN ax.regulation.published_on IS '게시일·발령일';
