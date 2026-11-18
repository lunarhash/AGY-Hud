# AGY-Hud

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <strong>한국어</strong> ·
  <a href="README.es.md">Español</a>
</p>

<p align="center">
  <a href="https://github.com/jarrodwatts/claude-hud"><code>claude-hud</code></a>에서 영감을 받아 제작된 <strong>Google Antigravity CLI (<code>agy</code>)</strong>용 무의존성 실시간 상태줄 HUD 및 네이티브 플러그인입니다.
</p>

<p align="center">
  <img src="../assets/preview.png" alt="AGY-Hud 미리보기" width="820" />
</p>

---

## 프리셋 레이아웃 미리보기

### `essential` (기본 2줄 반응형 HUD)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main*) │ ● working
Ctx █░░░░░░░ 14% │ 5h ███████░ 96.4% (↻2h15m) │ 7d ███████░ 99.1% (↻6d21h)
```

### `full` (전체 텔레메트리: 토큰 상세, 세션 시간, 캐시 적중률, 도구 및 서브에이전트 추적)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ⏱ 18m │ cache 86% │ ● working
Context █░░░░░░░░░ 14% (149k/1M) │ 5h █████████░ 96.4% left (↻ 2h 15m) │ 7d █████████░ 99.1% left (↻ 6d 21h)
▸ Bash │ ✓ Read ×6 · ✓ Write ×4 · ✓ Web ×3 │ 🤖 Image Generator
```

### `compact` (한 줄 컴팩트 레이아웃)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14% │ 5h 96.4% · 7d 99.1%
```

---

## 주요 기능

- **이중 사용량 한도 상시 표시 (`5h` + `7d` 주간 한도)**: 5시간 롤링 한도와 7일 주간 한도를 나란히 표시하며, 초기화 카운트다운(`↻`)과 과속 소진 경고 아이콘(`⚡`)을 함께 제공합니다.
- **모델별 한도 풀 자동 전환**: Gemini 모델 사용 시 `gemini-5h` / `gemini-weekly`를 표시하고, Claude 및 GPT 등 서드파티 모델로 전환하면 `3p 5h` / `3p 7d` 한도 풀로 자동 전환됩니다.
- **터미널 너비 자동 반응 및 다국어 라벨 지원 (`en`, `zh`, `ja`, `ko`, `es`)**: 80열 기본 터미널, 와이드 모니터(10칸 진행 바 + `149k/1M` 토큰 자동 확장), 좁은 분할 창에서도 줄바꿈 깨짐 없이 깔끔하게 정렬되며 한국어/한자 2열 너비를 정확히 계산합니다.
- **실시간 세션 텔레메트리 (`transcript.jsonl`)**: 현재 실행 중인 도구(`▸ Bash`), 완료된 도구 집계(`✓ Write ×20`), 활성 서브에이전트(`🤖 Image Generator`), 세션 경과 시간 및 캐시 적중률을 밀리초 단위로 빠르게 표시합니다.
- **대화형 TUI 설정 메뉴 (`agy-hud config`)**: 방향키로 이동하며 상단의 **실시간 컬러 미리보기**를 통해 5가지 테마와 4가지 진행 바 스타일 등 18가지 옵션을 즉시 변경할 수 있습니다.
- **외부 의존성 제로**: 순수 Python 3.8+ 표준 라이브러리만으로 동작하여 `npm`이나 `pip install` 없이 어떤 컴퓨터에서든 5초 만에 설치됩니다.

---

## 빠른 설치

### macOS & Linux

**한 줄 설치 명령어 (권장):**

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

또는 수동 클론 설치:

```bash
git clone https://github.com/lunarhash/AGY-Hud.git ~/.gemini/antigravity-cli/agy-hud-src
~/.gemini/antigravity-cli/agy-hud-src/install.sh
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

> 이미 `agy`가 실행 중인 상태에서 설치했다면, `agy` 입력창에 `/statusline enable`을 실행하거나 재시작하면 즉시 적용됩니다.

---

## 사용법 및 설정

### 1. 실시간 미리보기가 포함된 대화형 TUI 설정기 실행
```bash
agy-hud config
```
`↑/↓` 키로 항목 선택, `←/→/Space/Enter` 키로 값 변경, `s/q` 키로 저장 후 종료, `r` 키로 기본값 초기화를 지원합니다.

### 2. 자주 쓰는 CLI 명령어
```bash
# 4가지 프리셋 전체 미리보기
agy-hud preview --all

# 프리셋 변경: essential (기본값) | full | compact | minimal
agy-hud preset full

# 컬러 테마 변경 (8종): default | catppuccin | tokyo-night | dracula | rose-pine | nord | gruvbox | solarized
agy-hud set theme dracula
agy-hud themes

# 진행 바 스타일 변경 (6종): smooth (█▋░) | block (█░) | dot (●○) | line (━─) | shaded (▓░) | braille (⣿⣄⣀)
agy-hud set barStyle smooth
agy-hud bars

# 환경 진단 및 렌더링 속도 벤치마크
agy-hud doctor

# 한국어 라벨로 변경: en | zh | ja | ko | es
agy-hud set language ko

# 다른 컴퓨터에서 최신 버전으로 원클릭 업데이트
agy-hud update
```

### 3. `agy` 대화창에서 자연어로 바로 설정
전역 `/agy-hud` 스킬이 자동 등록되므로 `agy` 안에서 바로 말로 설정을 바꿀 수 있습니다:
- *"`/agy-hud`로 catppuccin 테마와 한국어 라벨로 바꿔줘"*

---

## 제거 방법

```bash
agy-hud uninstall
```

## 라이선스

MIT
