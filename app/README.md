# Drop My Info · MVP (`app/`)

이 웹 서비스는 **나의 PC에서만 동작하고 나만 사용한다.** 원본 파일과 DB는 내 PC에만 있고, AI는 내 **Claude 구독**(Claude Code CLI `claude -p`)을 쓴다. API 키·호출당 과금 없음. 설계: `../05_설계서_구현계획.md`.

## 가장 쉬운 실행 (시연용)
- 폴더 맨 위 **`시연시작.bat`을 더블클릭** → 시연용 깨끗한 연못(`app\demo-data`)에 샘플 자료를 넣고 브라우저를 연다(시연 리모컨 열림, ` 키로 숨기기).
- 내 자료로 실행: `powershell -ExecutionPolicy Bypass -File start-demo.ps1` · AI 없이: `-Fake` · 다른 포트: `-Port 8790`
- Claude가 실패해도(로그인 풀림 등) 규칙 정리로 대신해서 자료가 멈추지 않는다(`DMI_AI_FALLBACK=0`으로 끔).

## 노션 가져오기
- **zip(토큰 필요 없음)**: 노션 페이지 ··· → 내보내기 → 형식 'Markdown & CSV' → 받은 zip을 연못에 끌어 넣기.
- **API**: https://www.notion.so/profile/integrations 에서 '새 통합'(내부) 만들기 → 시크릿 복사 → `app\.env`에 `DMI_NOTION_TOKEN=시크릿` → 가져올 노션 페이지 ··· → 연결(Connections) → 만든 통합 추가 → 서버 다시 켜기 → 연못 입력줄에 `/노션`.

## 준비물
- Python 3.12 이상 (`python --version`)
- 실제 AI를 쓰려면 Claude Code CLI 설치 + 한 번 로그인: 터미널에서 `claude` 실행 → `/login`
  (로그인하지 않으면 자료는 저장·추출·키워드 검색까지 되고, 'AI 정리' 단계에서 "로그인되어 있지 않아요"로 실패한다. 로그인 후 [다시 시도])

## 방법 1. Docker 없이 로컬 실행 (지금 PC)

```powershell
cd C:\Users\aqua2\Documents\기말프로젝트\drop-my-info\app
python -m pip install -r requirements.txt
python -m dmi.main
```
브라우저에서 http://127.0.0.1:8780 을 연다. 데이터는 `app\data\`(DB `dmi.sqlite3`, 원본 `originals\`)에 쌓인다.

| 환경 변수 | 뜻 | 기본 |
|---|---|---|
| `DMI_AI` | `auto`(Claude CLI 찾으면 사용, 없으면 가짜) · `cli` · `bridge` · `fake`(AI 없이 규칙으로 정리) | `auto` |
| `DMI_CLAUDE_BIN` | (선택) claude 실행 파일 경로. 보통 비워 둔다. 없는 파일을 가리키거나 Claude 앱 업데이트로 경로가 바뀌면 호출할 때 자동으로 다시 찾는다 | PATH → Claude 데스크톱 앱의 최신 CLI |
| `DMI_CLAUDE_MODEL` | 연동 AI 모델. `sonnet`, `opus`, `default`(CLI 기본) | `haiku`(가장 저렴) |
| `DMI_DATA` / `DMI_PORT` | 데이터 폴더 / 포트 | `app\data` / 8780 |

AI 없이 발표 시연만 할 때: `$env:DMI_AI="fake"; python -m dmi.main`

## 방법 2. `docker compose up` (Docker Desktop 설치 후)

컨테이너 안에는 구독 로그인이 없다. 호스트에서 **AI 브리지**를 먼저 켜고, 컨테이너가 브리지에 부탁한다(05 §3).

```powershell
cd C:\Users\aqua2\Documents\기말프로젝트\drop-my-info\app
copy .env.example .env          # DMI_BRIDGE_TOKEN 값을 긴 임의 문자열로 바꾼다
# 1) 호스트: AI 브리지 (창 하나를 열어 둔다)
$env:DMI_BRIDGE_TOKEN="(.env와 같은 값)"; python -m bridge.claude_bridge
# 2) 컨테이너
docker compose up --build
```
- http://127.0.0.1:8780 접속. DB와 원본은 볼륨 `dmi-data`에 있어서 `docker compose down` 해도 남는다(`down -v`는 지운다).
- 컨테이너에서 브리지에 닿지 않으면(Docker Desktop 네트워크 설정에 따라 다름) 브리지를 `$env:DMI_BRIDGE_HOST="0.0.0.0"`으로 켠다. 토큰이 없으면 거절하지만, Windows 방화벽에서 8790은 개인 네트워크만 허용한다.
- 백업: `docker run --rm -v dmi-data:/data -v ${PWD}:/b alpine tar czf /b/dmi-backup.tgz /data`

## 테스트

```powershell
cd C:\Users\aqua2\Documents\기말프로젝트\drop-my-info\app
python -m unittest discover -s tests -t .
```
도메인(가드·정규화·검색 도우미), 어댑터(SQLite FTS5, 파일 저장소, txt·md·csv·docx·xlsx·pdf 추출, Claude CLI 파서), 서비스(성공·AI 실패·추출 실패·재시도·중복·직접 수정 보호·메모), HTTP 통합(실제 서버를 임시 포트로 띄움), AI 브리지(토큰·순차 처리)까지 59개.

## 폴더
```
app/
  dmi/domain.py          순수 로직: 모델, 🛡 가드, AI 결과 정규화, 검색 도우미
  dmi/ports.py           포트(Protocol): Repository, BlobStore, Extractor, AiAnalyzer, Clock, Worker
  dmi/services.py        유스케이스: Ingest, Processor(대기→추출→AI 정리→색인), Job, Library, Search
  dmi/adapters/          SQLite, 파일 저장소, 추출기, Claude CLI/브리지, 가짜 AI, HTTP, 워커
  dmi/main.py            조립 지점(의존성 주입)
  bridge/claude_bridge.py 호스트 AI 브리지
  web/                   prototype UI 그대로 + api.js(실제 백엔드 연결)
  tests/                 unittest
```
