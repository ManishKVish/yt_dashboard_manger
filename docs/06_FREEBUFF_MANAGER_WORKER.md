# 06 — Freebuff Manager–Worker Workflow

## Architecture
- **Manager (Antigravity):** Plans milestones, inspects logs/tests, writes `freebuff_bridge/NEXT_PROMPT.txt` + `TASK_BOARD.md`, verifies `LAST_RESULT.md`, and decides next steps.
- **Worker (Freebuff CLI `0.2.39` / Desktop):** Executes heavy edits, refactors, and generation tasks using Freebuff tokens, writing output to `freebuff_bridge/LAST_RESULT.md`.

## Global Setup (All Existing & New Projects)
- **Global Rule:** `C:\Users\cloudbase-admin\.gemini\config\rules\freebuff-manager-worker.md`
- **Global Skill:** `C:\Users\cloudbase-admin\.gemini\config\skills\freebuff-manager-worker\SKILL.md`
- **Launcher:** `C:\Users\cloudbase-admin\.gemini\config\scripts\launch_freebuff.ps1` and `freebuff_bridge/RUN_FREEBUFF.bat`

## Bridge Files (`kids-shorts-automator/freebuff_bridge/`)
- `NEXT_PROMPT.txt` — Exact task prompt for Freebuff.
- `TASK_BOARD.md` — Live system snapshot & current decision stage.
- `LAST_RESULT.md` — Worker's report after completing a task.
- `monitor_and_decide.py` — Checks live logins, quota, `reliability.db`, runways, and `performance_*.json` to generate `TASK_BOARD.md` and `NEXT_PROMPT.txt`.

## 1-Line Handoff Command for Freebuff
```text
Read C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\freebuff_bridge\NEXT_PROMPT.txt, execute every step, and write your full output to freebuff_bridge\LAST_RESULT.md.
```
