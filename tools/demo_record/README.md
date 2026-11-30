# 시연 녹화

메일을 보내지 않는 녹화용 서버를 따로 띄운 뒤 녹화한다 (같은 DB, 설정만 다름).

```bash
cd backend && MAILER=mock NAVIGATOR_DEV_EXPOSE_LINK=true .venv/bin/uvicorn app.site:site --host 127.0.0.1 --port 8012
cd tools/demo_record && npm install && npx playwright install chromium && node record.mjs   # → ~/Movies/Navigator_로컬시연.mp4
```

녹화하면 (가상)한빛전자통신에 진단·상담(확정)·매칭 기록이 생긴다. 녹화 후 지우려면 녹화 시작 시각 이후 org 101 행을 지운다.
