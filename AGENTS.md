# Agent rules — 0xTREAM (Chat vs. Streamer: Dungeon Corp)

These rules apply to every AI agent working in this repository.

## Asset overview is generated — never edit it directly

- `art_src/asset_overview.html` and `art_src/asset_index.json` are **generated** by `python tools/build_asset_overview.py`.
- Never append reports, cards, sections or notes to the overview HTML. Never duplicate an asset in it.
- It always lists **one card per actual file** in `art_src/game_assets/`. To change it, change `tools/asset_overview_template.html` / `tools/build_asset_overview.py` and rebuild.

## Signed per-asset work log — mandatory

- Every agent report belongs in **that asset's own log**: `art_src/logs/<asset path>.md` (for example `art_src/logs/sprites/janitor.png.md`).
- Append entries only with the tool, and **always sign your report**:
  ```powershell
  python tools/asset_log.py append --asset sprites/janitor.png --agent "<Agent name · Model>" --action note|proposal|improve|approved|applied|validated|rejected --summary "<one line>" --detail "<evidence/tests/files>" --file <path> --review reviews/<id>/iter-NN/comparison.html --rebuild
  ```
- One asset per entry. Batch work on several assets = one entry in each asset's log.
- `tools/build_review.py` and `tools/apply_review.py` auto-log `proposal` / `applied`; pass `--agent "<Agent name · Model>"` to both.
- Full rule + examples: [`docs/ASSET_LOG_RULE.md`](docs/ASSET_LOG_RULE.md).

## Asset change review loop — live game stays untouched until approved

- Never overwrite a live file in `assets/` during a proposal. Build a candidate and a review page:
  ```powershell
  python tools/build_review.py --id <id> --title "<title>" --game-path <path under assets/> --after <candidate> --notes "<changes>" --agent "<signature>"
  ```
- The user clicks **Approve** or **Improve** on `http://127.0.0.1:8770/reviews/<id>/iter-01/comparison.html` (or `http://127.0.0.1:8770/reviews/<id>/` for the latest pass).
- Improve → build `iter-02`, `iter-03`, … in the same review folder until approved.
- Approve only → `python tools/apply_review.py --id <id> --agent "<signature>"`, then validate, rebuild exports if relevant, and commit only the intended files.
- Full workflow: [`docs/REVIEW_WORKFLOW.md`](docs/REVIEW_WORKFLOW.md).

## Presentation link

- `http://127.0.0.1:8770/` serves the Asset Overview directly (`python tools/review_server.py --port 8770 --root art_src`).
- Site pages: **Project overview** (`/project`, what we have & what's coming soon), **Assets** (`/` or `/assets`) and **Pending approvals** (`/#approvals` or `/approvals`) — the review queue built from `art_src/reviews/`, refreshed live from `GET /api/reviews`. Every page has a **← Back** button and top navigation. Pending cards offer **Vote from here** (Approve / Improve) without opening the comparison page; from an external static copy the page posts to `http://127.0.0.1:8770` when the review server is running, otherwise it keeps the vote locally with Download / Copy decision fallbacks. The **🪄 Magic wand** button analyzes every pending candidate and generates a recommended improvement (`tools/review_analysis.py`, live via `GET /api/recommendations`, embedded at build for offline/static use).
- Review pages: `http://127.0.0.1:8770/reviews/<id>/` (latest pass) and `.../iter-NN/comparison.html`.
- Web demo launcher: the overview's **Launch demo test** button opens `http://127.0.0.1:8770/demo/`, serving `builds/web/`.

## General

- Do not overwrite or commit unrelated work-in-progress files (check `git status` first). Commit only files relevant to your task.
- Asset metadata descriptions live in `tools/build_asset_overview.py` (`INFO`); update them there when an asset changes meaningfully.
