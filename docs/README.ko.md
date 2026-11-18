# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.1.1-38bdf8?style=flat-square" alt="Version v1.1.1" />
  <img src="https://img.shields.io/badge/python-3.8%2B-22c55e?style=flat-square" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/dependencies-zero-a855f7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-f59e0b?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.ja.md">日本語</a> ·
  <strong>한국어</strong> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.ru.md">Русский</a>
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
Ctx █▏░░░░░░ 14.2% │ 5h ███████▌ 94.2% (↻2h15m) │ 7d ███████▏ 88.5% (↻5d22h)
```

### `full` (전체 텔레메트리: 토큰 상세, 대화 턴 수, 세션 시간, 캐시율, 작업 대상 파일 및 서브에이전트)
```text
[Gemini 4 Carbon · high] Ultra │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ 💬 8 │ ⏱ 18m │ cache 86% │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ Edit renderer.py │ ✓ Write ×20 · ✓ Bash ×19 · ✓ Read ×14 │ 🤖 Image Generator
```

### `compact` (한 줄 컴팩트 레이아웃)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 주요 기능

- **고정밀 서브픽셀 진행 바 (`smooth` & `braille`)**: 1/8 단위의 부드러운 블록 바(`█▉▊▋▌▍▎▏`)와 점자 바(`⣿⣷⣧⣇`)를 포함해 총 6가지 진행 바 스타일을 지원합니다.
- **이중 한도 상시 표시 (`5h` + `7d` 주간 한도) 및 페이스 눈금**: 5시간 롤링 한도와 7일 주간 한도를 나란히 표시하며, 초기화 카운트다운(`↻`), 과속 소진 경고(`⚡`), 진행 바 내부 목표 눈금(`│`)을 함께 표시합니다.
- **모델별 한도 풀 자동 전환**: Gemini 사용 시 `gemini-5h` / `gemini-weekly`를 표시하고, Claude 및 GPT 등 서드파티 모델 전환 시 자동으로 `3p 5h` / `3p 7d` 풀로 전환됩니다.
- **실시간 작업 파일 추적 및 초고속 증분 캐시 (`0.10ms`)**: 현재 수정 중인 파일이나 명령어(`▸ Edit renderer.py`), 도구 호출 횟수(`✓ Write ×20`), 서브에이전트(`🤖 Image Generator`), 턴 수(`💬 8`), 캐시 적중률을 초고속으로 렌더링합니다.
- **컨텍스트 압축 알림 (`/compact`)**: 컨텍스트 사용량이 `≥85%`에 도달하면 자동으로 `(/compact)` 알림을 표시합니다.
- **8가지 테마, 4가지 구분선 및 7개 국어 라벨 지원**: `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` 테마와 7개 언어(`en`, `zh`, `zh-tw`, `ja`, `ko`, `es`, `ru`)를 완벽 지원합니다.
- **대화형 TUI 설정기, 환경 진단 및 기기 간 설정 동기화**: `agy-hud config` 실시간 컬러 미리보기, `agy-hud doctor` 속도 벤치마크, `export` / `import` 설정 동기화를 제공합니다.

---

## 빠른 설치

### macOS & Linux

```bash
curl -fsSL https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.sh | bash
```

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
```

---

## 사용법 및 설정

```bash
# 실시간 컬러 미리보기가 포함된 대화형 TUI 설정기 실행
agy-hud config

# 프리셋, 8가지 테마, 6가지 진행 바 스타일 미리보기
agy-hud preview --all
agy-hud themes
agy-hud bars

# 프리셋 변경: essential | full | compact | minimal
agy-hud preset full

# 테마, 진행 바 스타일, 언어 변경
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language ko

# 환경 진단, 설정 내보내기/가져오기 및 업데이트
agy-hud doctor
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## 제거 및 라이선스

```bash
agy-hud uninstall
```

MIT License
