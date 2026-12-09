#!/usr/bin/env bash
# 시연 전 점검: 의미 비교 모델(BGE-M3), 생성형 AI 꺼짐, 재임베딩 필요 여부.
#   ./scripts/check_demo.sh                       # 맥 :8000 (app.site)
#   BASE_URL=http://127.0.0.1:8123/api ./scripts/check_demo.sh
# 서버를 띄운 상태에서 실행. 마지막 항목(문장 의미 비교)은 backend/.venv 와 backend/.env 를 그대로 씀.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE_URL="${BASE_URL:-http://127.0.0.1:8000/api}"
PY="${PYTHON:-python3}"
fail=0
ok()   { echo "  [정상] $*"; }
bad()  { echo "  [확인] $*"; fail=1; }

echo "1. 서버 상태 ($BASE_URL/health)"
health=$(curl -sf "$BASE_URL/health") || { echo "  [확인] 서버 응답 없음. 서버를 먼저 켜야 함"; exit 1; }
read -r embedder model reindex extractor <<<"$("$PY" -c '
import json, sys
h = json.load(sys.stdin); e = h["embedding"]
print(e["embedder"], e["model"], str(e["reindex_needed"]).lower(), h["requirement_extractor"]["mode"])' <<<"$health")"
[ "$embedder" = "bge_m3" ] && ok "의미 비교 모델: $model" || bad "의미 비교 모델이 $embedder ($model). backend/.env 에 EMBEDDER=bge_m3 필요"
[ "$reindex" = "false" ] && ok "벡터 모두 현재 모델로 만들어져 있음" \
  || bad "벡터 일부가 현재 모델과 다름. backend 에서 python -m app.reembed 실행 필요"
[ "$extractor" = "rules" ] && ok "공고 조건 뽑기: 규칙 (생성형 AI 안 씀)" \
  || bad "공고 조건 뽑기가 생성형 AI 사용 중. backend/.env 에 REQUIREMENT_EXTRACTOR=rules 필요"

echo "2. 상담 AI 판단 모드"
mode=$(curl -sf -H "X-User-Id: 4" "$BASE_URL/navigator/ai/prompts" | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["mode"])' 2>/dev/null)
[ "$mode" = "rules" ] && ok "자격 판단 · 사업 목적 부합 · 결과서: 규칙 (생성형 AI 꺼짐)" \
  || bad "상담 AI 판단 모드가 '${mode:-확인 불가}'. backend/.env 에 AI_JUDGE_MODE=rules 필요"

echo "3. 문장 의미 비교 (backend/.venv)"
VENV_PY="$ROOT/backend/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "  [건너뜀] backend/.venv 없음"
else
  (cd "$ROOT/backend" && "$VENV_PY" - <<'PY'
import numpy as np
from app.config import get_settings
from app.services.embedding import get_embedder
s = get_settings()
a, b, c = "전술통신 부품 국산화 개발", "군 무전기 핵심 소자를 직접 만든다", "커피 원두 납품 계약"
va, vb, vc = get_embedder().embed([a, b, c])
ab, ac = float(np.dot(va, vb)), float(np.dot(va, vc))
print(f"  모델 {s.embedder} ({s.embedding_model_path})")
print(f"  '{a}' ↔ '{b}': {ab:.2f}")
print(f"  '{a}' ↔ '{c}': {ac:.2f}")
# BGE-M3 는 관계없는 문장도 0.3~0.4 대가 나온다. 차이 0.05 이상이면 뜻을 구분하는 것으로 본다
print("  [정상] 뜻이 가까운 문장이 더 높음" if ab >= ac + 0.05 else "  [확인] 뜻 차이를 구분하지 못함 (hash 모델이면 이렇게 나옴)")
PY
  ) || bad "의미 비교 실행 실패 (모델 파일·패키지 확인 필요)"
fi

echo
[ $fail -eq 0 ] && echo "결과: 시연 설정 정상" || echo "결과: [확인] 항목 조치 필요"
exit $fail
