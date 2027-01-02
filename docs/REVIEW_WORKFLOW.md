# Asset Upgrade Review Loop (Before → After → Approve / Improve)

This is the working agreement for every asset brief after the initial build.

> **You send an asset brief → I upgrade a working copy → I open a Before/After comparison page → you click Approve or Improve → Approve updates the game, Improve starts the next pass with your notes.**

Nothing in the live game changes until **Approve** is clicked.

## 1. The loop from the user's side

1. **Send the brief** — in chat or via the exported `.md` edit brief from the Asset Overview (`http://127.0.0.1:8770/` while the server is running, or open `art_src/asset_overview.html`). Open any asset card for its detail view: preview, description, signed **Work log**, and your notes. A brief can target one asset or a batch.
   The overview's top bar also switches to **Pending approvals** (`http://127.0.0.1:8770/#approvals`): a review queue of every candidate waiting for your Approve / Improve click (plus improve-requested, ready-to-apply and applied passes), with previews and links to each comparison page. It refreshes live while the review server is running. Click **🪄 Magic wand · suggest improvements** there to analyze every pending result and generate a recommended improvement (findings + a ready-to-use Improve note) for each candidate.
2. **I prepare a candidate** in a review folder. The original game asset stays untouched. The original is copied as `before/`, the upgraded version as `after/`. A signed `proposal` entry is appended automatically to that asset's work log (`art_src/logs/<asset path>.md`).
3. **A comparison page opens in the browser**, for example:
   `http://127.0.0.1:8770/reviews/<review_id>/iter-01/comparison.html`
   (short link to the latest pass: `http://127.0.0.1:8770/reviews/<review_id>/`)
   It shows:
   - **Before** (current live game asset) and **After** (proposed upgrade)
   - **Side by side** and **Wipe compare** views (drag slider to inspect exact changes)
   - Change notes for this pass + the original brief
   - Earlier passes (for iteration 2+)
   - **Approve — update the game** and **Improve — another pass** buttons, with a feedback box
4. **You click a button** (add a comment in the feedback box first when choosing Improve; optional for Approve).
   - The decision is saved immediately to `art_src/reviews/<id>/iter-NN/decision.json`.
   - The page confirms what to do next. Send any message in chat (or say “approved” / “improve”) to trigger the next turn.
5. **If you clicked Approve:** I apply the `after/` file to `assets/<game_path>`, sync the inspection copy in `art_src/game_assets/`, append a signed `applied` entry to the asset's work log, regenerate the asset overview and manifest, run the relevant validation/smoke tests, rebuild exports when the asset ships in them, commit, and report the applied pass with the after image.
6. **If you clicked Improve:** I take your written notes, create the next iteration (`iter-02`, `iter-03`, …) with a new candidate in `after/`, and open a fresh comparison page. Your previous iteration and its decision stay in the history list. The game still does not change.
7. **Repeat** until you approve. The review is only complete when you click Approve.

If you want to change a decision before telling me, just click the other button again — the newest click overwrites `decision.json`.

## 2. What the buttons do

| Button | Meaning | What happens on the next turn |
|---|---|---|
| **✓ Approve** | “This pass is good — put it in the game.” | `tools/apply_review.py` copies the approved candidate over the live game asset; overview/manifest regenerate; tests/rebuild/commit follow. |
| **✎ Improve** | “Keep working on it with these notes.” | A new iteration is generated from the notes and a new comparison page opens. Live game asset stays unchanged. |

The review page also has **Copy decision text** and **Download decision (.json)** fallbacks. If the local review server is not running, decisions are stored in that browser via localStorage instead of `decision.json`; paste the copied text or attach the JSON in chat and I will resume the loop.

## 3. Folder layout

```text
art_src/
└── reviews/
    └── <review_id>/
        ├── meta.json                 # title, target game_path, iterations, status, applied info
        ├── brief.md                  # original brief (if provided)
        ├── decisions.log             # compact chronological log of clicks
        └── iter-01/
            ├── before/before.png     # copy of the live game asset at review time
            ├── after/after.png       # candidate for this pass
            ├── pass.json             # files, dimensions, notes, timestamps
            ├── comparison.html       # the interactive comparison page
            └── decision.json         # written by Approve / Improve button
```

For an approved review, `tools/apply_review.py` also keeps an audit copy in `approved/` and a backup of the replaced live file as `iter-NN/before/applied_backup.<ext>`.

Each review pass also appends a signed entry to the asset's own work log:

```text
art_src/
├── asset_overview.html          # generated: Assets page (one card per asset, detail view + logs + notes) + Pending approvals page
├── logs/
│   └── sprites/janitor.png.md   # signed work log for sprites/janitor.png (append via tools/asset_log.py)
└── reviews/
    └── <review_id>/ ...
```

**Rule:** agents never edit `asset_overview.html` and never paste reports into it — every report goes into the specified asset's log with the agent's signature. Full rule: [`docs/ASSET_LOG_RULE.md`](ASSET_LOG_RULE.md).

`art_src/` is Git-ignored; review pages, candidates and notes are local working files. The tooling in `tools/` is committed.

## 4. Tooling reference

All scripts use only the system Python + Pillow/NumPy already used by the asset generators.

### Review server (required for instant button → disk saving)

```powershell
python tools/review_server.py --port 8770 --root art_src
```

- Listens on `127.0.0.1:8770` only; serves `art_src/` and exposes `/api/health`, `/api/decision`, `/api/reviews`, `/api/recommendations`, `/api/demo`.
- **Presentation link:** `http://127.0.0.1:8770/` (or `/overview`) serves the Asset Overview directly. Its **Pending approvals** page (`/#approvals`) is generated from `art_src/reviews/` and refreshes live from `GET /api/reviews`; offline it falls back to the snapshot embedded at page build (including the Magic wand recommendations).
- **Demo link:** the overview's **▶ Launch demo test** button opens `http://127.0.0.1:8770/demo/`, which serves the exported playable web build from `builds/web/` (override with `--demo-root`). `GET /api/demo` reports availability and any missing build files.
- **Review links:** `http://127.0.0.1:8770/reviews/<id>/` redirects to the latest `comparison.html`; `.../iter-NN/comparison.html` opens a specific pass.
- **Project overview & navigation:** `http://127.0.0.1:8770/project` (alias `/roadmap`) serves the generated Project Overview — what we have (shipped content, builds, applied upgrades) and what's coming soon (live review queue + roadmap). `GET /assets` aliases the Asset Overview and `GET /approvals` redirects to its Pending approvals view. Every page has a **← Back** button plus links to Overview, Assets and Pending approvals.
- **Vote from here:** pending approvals cards on the overview have **✓ Approve** / **✎ Improve…** controls, so a decision can be cast without opening the comparison page. When the review server is running, the vote saves directly to `decision.json` (also from the published static overview via `http://127.0.0.1:8770`); when it is unreachable the vote is kept in the browser with Download / Copy decision fallbacks. `GET /api/reviews`, `GET /api/recommendations`, `GET /api/demo` and `POST /api/decision` are CORS-enabled for that external use.
- Writes decisions to `art_src/reviews/<id>/iter-NN/decision.json`.
- Health check: `curl http://127.0.0.1:8770/api/health`
- While working in this session the server is kept running persistently.

### Build a comparison page (one iteration)

```powershell
python tools/build_review.py `
  --id janitor_mop `
  --title "Janitor — glowing mop upgrade" `
  --game-path sprites/janitor.png `
  --after art_src/work/janitor_mop_v2.png `
  --notes "Bigger purple mop glow, gold apron trim, brighter bucket rim." `
  --brief-file art_src/briefs/janitor_mop.md `
  --agent "OpenCode · DeepSeek V4.1 Flash"
```

- `--before` is optional; it defaults to the live asset at `assets/<game-path>`.
- `--iteration` is optional; omit it to create the next pass automatically (`iter-01`, `iter-02`, …).
- `--kind` is `auto | image | audio | other`; images get side-by-side + wipe compare, audio gets before/after players.
- `--agent` is the signature written into the asset's signed work log; use your real agent name/model.
- The script prints `REVIEW_READY`, the file path and the browser URL, appends a `proposal` entry to `art_src/logs/<game-path>.md`, and rebuilds the Asset Overview. It never edits `assets/`.
- `python tools/build_review.py --refresh-existing` re-renders every existing `comparison.html` with the current `tools/review_template.html` (keeping candidates, notes, history and decisions) — use it after changing the review page layout or navigation.

### Magic wand — recommended improvements

`tools/review_analysis.py` inspects each pending candidate (status `awaiting-approval` or `improve`) and turns the measurements into findings plus a ready-to-use Improve note:

- **Images:** shared candidate file with another review, shared 4-view source sheet in `art_src/props_views/`, slice-strip sanity (unique frames and repeat runs, baked full-width opaque bars, content clipped at tile edges, tile fill %, off-centre drift, baseline jumps, flat palette), single-image checks (tile coverage, edge clipping, palette, size drift versus `before/`, candidate identical to `before/`), missing change notes.
- **Audio (WAV):** peak / clipping, quiet mix, silent tail, duration drift versus `before/`.
- Output per review: `verdict` (`ready` / `close` / `rework`), `score` 0–100, `summary`, `findings` (each with `detail` and `fix`), and `recommendation` (the Improve note).

Where it runs:

- **Pending approvals → 🪄 Magic wand** calls `GET /api/recommendations?refresh=1` and shows a *Recommended improvement* panel on every pending card: verdict, score, findings and the suggested Improve note, with **Send Improve request** (posts `decision=improve` with the note as the comment; offline it copies the text instead) and **Copy recommendation**. Clicking the wand again hides the panels.
- `GET /api/reviews` also includes each pending review's `analysis`, and `tools/build_asset_overview.py` embeds the same analysis at build time, so the wand works offline and on the static GitHub Pages overview (using the last built snapshot).
- CLI: `python tools/review_analysis.py [art_src]` prints the JSON payload for every pending review.

### Apply an approved pass

```powershell
python tools/apply_review.py --id janitor_mop --agent "OpenCode · DeepSeek V4.1 Flash"                 # latest approved iteration
python tools/apply_review.py --id janitor_mop --iteration 2 --agent "OpenCode · DeepSeek V4.1 Flash"   # specific iteration
```

- Refuses to run if the latest/specified decision is not `approved` (Improve never touches the game).
- Copies the approved `after/` file to `assets/<game_path>`, syncs `art_src/game_assets/`, appends a signed `applied` entry to the asset's work log, regenerates the asset overview + index, and updates `meta.json` / `decisions.log`.
- After applying, the agent runs the relevant checks:

```powershell
godot --headless --path . --import
godot --headless --path . --script res://tools/verify_data.gd
python tools/run_smoke_tests.py --quick        # or --campaign for gameplay changes
godot --headless --path . --export-release "Web" builds/web/index.html
godot --headless --path . --export-release "Windows Desktop" builds/windows/DungeonCorp.exe
```

- Then commits the applied asset + rebuilt exports are refreshed and reports the result with the comparison/after screenshot.

### 3D VFX models (FX hook)

- **Candidates only (not live):** the 16 animated 3D VFX GLBs are authored under `art_src/work/fx3d/out/<name>/<name>.glb` (`fx_spark`, `fx_slash`, `fx_ring`, `fx_bubble`, `fx_telegraph`, `fx_flame`, `fx_dust`, `hazard_lava`, `hazard_dust`, `mess_mud`, `mess_grease`, `mess_acid`, `mess_oil`, `mess_gold`, `mess_slime`, `mess_ink`). They stay out of `assets/` until each is approved through the review loop.
- **Hook contract:** once an approved GLB is applied to `res://assets/models/fx/<name>.glb` (and `--import` is run), `SpriteFactory.has_fx_model(name)` turns true and the arena switches that FX from its 2D billboard/ground quad to the 3D model automatically, per name. The GLB root is a `Node3D` with an `AnimationPlayer`; `SpriteFactory.fx_model(name, scale)` disables shadows, sets the first clip to loop and auto-plays it, and applies the scale. Transparency fades go through `SpriteFactory.set_fx_transparency(node, alpha)` so both 2D meshes and 3D GLB roots work. **No GLB = the existing 2D path runs unchanged** (dormant hook), and `player.gd`, `boss.gd`, enemy elite rings and GPUParticles keep their 2D textures.
- **Verifier:**

```powershell
godot --headless --path . --script res://tools/verify_fx_models.gd
```

Prints one JSON line per FX name (installed / passed / meshes / clips / AABB extent / hook checks) plus a summary. Exits 0 when every installed model passes, or when none are installed (`no FX models installed; hook dormant`). Run `godot --headless --path . --import` after copying GLBs in, and `python tools/run_smoke_tests.py --quick` to confirm the wired arena code still runs.
- **Approval gate:** GLBs only take effect after approval + `apply_review.py` + `--import`; never leave temporary copies in `assets/models/fx/`.

### Manual decision fallback (if a button cannot be clicked)

Create `art_src/reviews/<id>/iter-NN/decision.json` by hand:

```json
{
  "review_id": "janitor_mop",
  "iteration": 1,
  "decision": "approved",
  "comment": "Looks great — apply it.",
  "created_at": "2027-01-02T10:00:00Z",
  "source": "manual"
}
```

`decision` must be `"approved"` or `"improve"`. For `"improve"`, put the requested changes in `comment`.

## 5. Notes & constraints

- **Before** is always the live asset at the moment the iteration is built, so each new pass compares against the current game state.
- **Improve never modifies the game.** Only an approved iteration is applied.
- **One review folder per brief/asset**; iterations chain inside it so you can revisit earlier passes from the history links.
- For image briefs, edits are made with the project's Python/Pillow/NumPy pipelines (or `tools/process_sprites.py` for new green-screen art), keeping the target dimensions/anchors/paths compatible unless the brief asks to change them.
- For audio briefs, targets use `/api/decision` identically; the comparison page shows two players.
- **Original assets are never deleted on Improve.** If an approved change needs a rollback, the previous file is preserved at `iter-NN/before/applied_backup.<ext>`.
