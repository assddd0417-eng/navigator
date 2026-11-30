#!/bin/sh
# 맥 Chromium 은 --lang 을 무시하고 AppleLanguages 를 따른다. 파일 선택 버튼 같은 기본 문구를 한국어로
exec "$REAL_CHROME" "$@" -AppleLanguages '(ko-KR)'
