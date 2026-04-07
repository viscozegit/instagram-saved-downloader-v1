# 📸 Instagram Saved Downloader V1

인스타그램에 저장된 게시물을 선택해서 한 번에 ZIP으로 다운로드하는 **로컬 전용** 웹앱입니다.

> 외부 서버 없음 · 데이터 외부 전송 없음 · 로컬에서만 동작

---

## ✨ 주요 기능

- **Session ID 로그인** — 비밀번호 입력 없이 브라우저 쿠키 그대로 사용
- **저장 게시물 전체 로드** — 이미지 / 영상 / 캐러셀 모두 지원
- **썸네일 그리드** — 저장 날짜 표시, 영상·캐러셀 배지
- **개별/전체 선택** — 클릭으로 토글, 전체선택/해제 버튼
- **ZIP 다운로드** — 선택 항목만 `YYYYMMDD_id.확장자` 형식으로 재패키징

---

## 🛠 기술 스택

| 구분 | 내용 |
|------|------|
| Frontend | HTML / CSS / Vanilla JS (단일 `.html`) |
| Backend | Python 3.9+ · Flask · requests |
| 인증 방식 | Instagram Session ID (쿠키) |
| 외부 의존성 | 없음 (로컬 전용) |

---

## 🚀 실행 방법

### 1. 의존성 설치

```bash
pip3 install flask requests
```

### 2. 서버 실행

```bash
python3 app.py
```

브라우저에서 자동으로 `http://localhost:8080` 이 열립니다.

---

## 🔑 Session ID 복사 방법

비밀번호 없이 현재 로그인된 브라우저 세션을 그대로 사용합니다.

1. Chrome에서 **instagram.com** 접속 (로그인 상태)
2. **F12** → **Application** 탭 → **Cookies** → `https://www.instagram.com`
3. `sessionid` 항목의 Value 복사
4. 앱의 Session ID 입력란에 붙여넣기

---

## 📁 파일 구조

```
instagram-saved-downloader-v1/
├── app.py                      # Flask 로컬 서버
├── instagram-downloader.html   # 웹 UI (단일 파일)
├── requirements.txt            # 의존성 목록
└── README.md
```

---

## ⚠️ 주의사항

- 인스타그램 API 정책 변경 시 동작하지 않을 수 있습니다
- Session ID는 로컬 `.instagram_session.json`에만 저장되며 외부로 전송되지 않습니다
- 개인 용도로만 사용하세요
