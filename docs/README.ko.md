# AGY-Hud

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.9.3-38bdf8?style=flat-square" alt="Version v1.9.3" />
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

### `full` (전체 텔레메트리: Orchestrator 듀얼 모델 분할, 토큰 상세, 턴 수, 세션 시간, 캐시율, 작업 대상, `/swarm` 및 서브에이전트)
```text
[Orch · Carbon·high → ▸Neon·high] Ultra v1.6.4 │ auto │ ~/Projects/AGY-Hud git:(main* ↑1 ~2) │ ● working
Context █▍░░░░░░░░ 14.2% (149k/1M) │ 💬 8 (P:3·E:7 E:74%) │ ⏱ 18m │ cache 86%
5h █████████▌ 96.4% left (↻ 2h 15m) │ 7d █████████▊ 99.1% left (↻ 6d 21h)
▸ FastEdit renderer.py +1 │ ✓ Read ×14 · ✓ FastSearch ×8 │ 🐝 Swarm ▸ 2 (api, ui) · 1 idle
```

### `compact` (한 줄 컴팩트 레이아웃)
```text
[Carbon · high] │ auto │ ~/AGY-Hud git:(main*) │ Ctx 14.2% │ 5h 96.4% · 7d 99.1%
```

---

## 주요 기능

- **Orchestrator 듀얼 모델 추적 및 분할 텔레메트리**: `settings.json`에서 Planner / Executor 모델과 Effort 수준을 읽어 현재 활성 단계를 강조 표시하고(`[Orch · Carbon·high → ▸Neon·high]`, `display.orchestratorStyle` 설정 가능), 한도 풀을 정확히 라우팅하며 단계별 스텝 수와 Executor 토큰 분담 비율(`💬 8 (P:3·E:7 E:74%)`)을 표시합니다.
- **고정밀 서브픽셀 진행 바 (`smooth` & `braille`)**: 1/8 단위의 부드러운 블록 바(`█▉▊▋▌▍▎▏`)와 점자 바(`⣿⣷⣧⣇`)를 포함해 총 6가지 진행 바 스타일을 지원합니다.
- **이중 한도 상시 표시 (`5h` + `7d` 주간 한도), 페이스 눈금 및 소진 예측 ETA**: 5시간 롤링 한도와 7일 주간 한도를 나란히 표시하며, 초기화 카운트다운(`↻`), 과속 경고(`⚡`), 소진 예측 시간(`⚡~1h15m→0%`), 바 내부 목표 눈금(`│`)을 제공합니다.
- **네이티브 `agy v1.6+` 텔레메트리, `/swarm` 및 MCP 도구 단축 표시**: 제로 I/O `current_usage` 캐시 적중률, 실행 중/완료 서브에이전트, 네이티브 `/swarm` 배지(`🐝 Swarm`), `⚠ Approve` / `📥 +N` / `vim.mode` 표시, `agy-fast` 및 MCP 도구명 축약(`FastSearch`, `FastEdit`, `srv:tool`), Git Worktree(`⎇`) / `REBASE` 및 대형 저장소 타임아웃 폴백을 지원합니다.
- **2단계 컨텍스트 경고, `agy` CLI 및 HUD 백그라운드 자동 업데이트, 무손실 재시작 (`agy-r`) 및 캐시 정리**: `≥200k` 사전 경고 및 `(/compact)` 힌트, 열린 세션에 영향 없이 6시간마다 백그라운드로 `agy` CLI를 사전 업데이트하는 3상태 버전 표시(`v1.6.4→1.6.5` / 준비 완료 `v1.6.4↻1.6.5`), `Ctrl+D` 후 같은 창에서 대화를 즉시 이어가는 `agy-r`(`agy-reload`), HUD 자동 업데이트 및 `agy-hud clean`을 제공합니다.
- **8가지 테마, 4가지 구분선 및 7개 국어 라벨 지원**: `default`, `catppuccin`, `tokyo-night`, `dracula`, `rose-pine`, `nord`, `gruvbox`, `solarized` 테마와 7개 언어(`en`, `zh`, `zh-tw`, `ja`, `ko`, `es`, `ru`)를 완벽 지원합니다.
- **대화형 TUI 설정기, 환경 진단 및 기기 간 설정 동기화**: `agy-hud config` 실시간 컬러 미리보기, `agy-hud doctor` 속도 벤치마크 및 CLI 버전 점검, `export` / `import` 설정 동기화를 제공합니다.
- **선택형 멀티 백엔드 위임 엔진 (`agy-worker`, 기본 비활성화 · 옵트인)**: 신규 설치 시 기본 비활성화(`enabled: false`, `showDevin: false`)로 깔끔한 HUD를 유지하며, 필요할 때만 `agy-worker session set auto` 또는 `agy-worker config set enabled true`로 Devin / Codex / Claude CLI 위임을 활성화할 수 있습니다.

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

# 테마, 진행 바 스타일, 언어, Orchestrator 스타일 변경
agy-hud set theme dracula
agy-hud set barStyle smooth
agy-hud set language ko
agy-hud set display.orchestratorStyle both

# 환경 진단, 캐시 정리, 무손실 agy CLI 리로드, 설정 동기화 및 업데이트
agy-hud doctor
agy-hud clean --days 14
agy-r                  # agy-reload 별칭 (Ctrl+D 후 같은 창에서 대화 이어가기)
agy-hud export my-hud.json
agy-hud import my-hud.json
agy-hud update
```

## 제거 및 라이선스

```bash
agy-hud uninstall
```

MIT License
