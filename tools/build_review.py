#!/usr/bin/env python3
"""Creates a before/after review page for one asset upgrade iteration.

    python tools/build_review.py --id janitor_mop --title "Janitor — glowing mop upgrade" \
        --game-path sprites/janitor.png --after art_src/work/janitor_v2.png \
        --notes "Bigger purple mop glow, gold trim on apron, brighter bucket rim." \
        --brief-file art_src/briefs/janitor_mop.md

- The "before" defaults to the live game asset in assets/<game-path>.
- Each call creates the next iteration folder under art_src/reviews/<id>/iter-NN/.
- Writes comparison.html + pass.json and updates meta.json. Never edits the game asset.
- Open the printed URL while tools/review_server.py is running to click Approve / Improve.

Approval handling: tools/apply_review.py applies an approved iteration to the game.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import wave
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
REVIEW_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
AUDIO_EXT = {".wav", ".ogg", ".mp3"}
MODEL_EXT = {".glb"}
REVIEW_PORT = 8770

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_log  # noqa: E402


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def human_time() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def fmt_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.2f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} B"


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def describe_media(path: Path) -> str:
    ext = path.suffix.lower()
    parts = []
    if ext in IMAGE_EXT and ext != ".svg":
        try:
            from PIL import Image
            with Image.open(path) as im:
                parts.append(f"{im.width}×{im.height} px")
        except Exception:
            pass
    elif ext in AUDIO_EXT and ext == ".wav":
        try:
            with wave.open(str(path), "rb") as w:
                parts.append(f"{w.getnframes() / float(w.getframerate()):.2f}s")
                parts.append("stereo" if w.getnchannels() == 2 else "mono")
                parts.append(f"{w.getframerate() // 1000} kHz")
        except Exception:
            pass
    elif ext in MODEL_EXT:
        parts.append("binary glTF")
    parts.append(fmt_size(path.stat().st_size))
    return " · ".join(parts)


def image_ui(kind: str, before_rel: str, after_rel: str, before_name: str, after_name: str, before_desc: str, after_desc: str) -> str:
    if kind != "image":
        return ""
    b = quote(before_rel)
    a = quote(after_rel)
    return f'''
      <div class="image-ui">
        <div class="compare-toolbar">
          <div class="tabs" role="tablist" aria-label="Comparison view">
            <button class="tab active" type="button" data-view="side" role="tab" aria-selected="true">Side by side</button>
            <button class="tab" type="button" data-view="wipe" role="tab" aria-selected="false">Wipe compare</button>
          </div>
          <span class="toolbar-hint">Click an image to open it full-size in a new tab.</span>
        </div>
        <div class="view view-side active" id="viewSide">
          <div class="side-grid">
            <figure class="compare-panel before-panel">
              <figcaption><span class="chip before-chip">BEFORE</span><span class="chip-sub">live game asset</span><a class="open-link" href="{b}" target="_blank" rel="noopener">open ↗</a></figcaption>
              <a class="stage checker" href="{b}" target="_blank" rel="noopener" title="Open before image full-size"><img src="{b}" alt="Before: {esc(before_name)}" draggable="false"></a>
              <div class="panel-meta">{esc(before_desc)} <span>· {esc(before_name)}</span></div>
            </figure>
            <figure class="compare-panel after-panel">
              <figcaption><span class="chip after-chip">AFTER</span><span class="chip-sub">proposed upgrade</span><a class="open-link" href="{a}" target="_blank" rel="noopener">open ↗</a></figcaption>
              <a class="stage checker" href="{a}" target="_blank" rel="noopener" title="Open after image full-size"><img src="{a}" alt="After: {esc(after_name)}" draggable="false"></a>
              <div class="panel-meta">{esc(after_desc)} <span>· {esc(after_name)}</span></div>
            </figure>
          </div>
        </div>
        <div class="view view-wipe" id="viewWipe">
          <div class="wipe-stage checker" id="wipeStage" style="--pos: 50%;">
            <img class="wipe-before" src="{b}" alt="Before: {esc(before_name)}" draggable="false">
            <div class="wipe-after-clip" id="wipeAfterClip"><img class="wipe-after" src="{a}" alt="After: {esc(after_name)}" draggable="false"></div>
            <div class="wipe-divider" id="wipeDivider"><span class="wipe-knob">↔</span></div>
            <span class="wipe-label left">AFTER</span>
            <span class="wipe-label right">BEFORE</span>
          </div>
          <div class="wipe-controls"><span>0%</span><input id="wipeRange" type="range" min="0" max="100" step="1" value="50" aria-label="Wipe position between after on the left and before on the right"><span>100%</span></div>
          <p class="toolbar-hint centered">Left of the gold handle is the proposed <b>After</b> · right is the current <b>Before</b>. Drag the slider to inspect details.</p>
        </div>
      </div>'''


def audio_ui(kind: str, before_rel: str, after_rel: str, before_name: str, after_name: str, before_desc: str, after_desc: str) -> str:
    if kind != "audio":
        return ""
    b = quote(before_rel)
    a = quote(after_rel)
    return f'''
      <div class="audio-ui">
        <div class="audio-grid">
          <figure class="compare-panel audio-panel before-panel">
            <figcaption><span class="chip before-chip">BEFORE</span><span class="chip-sub">live game asset</span></figcaption>
            <div class="audio-body"><div class="audio-glyph">♪</div><div class="audio-info"><strong>{esc(before_name)}</strong><span>{esc(before_desc)}</span><audio controls preload="auto" src="{b}"></audio></div></div>
          </figure>
          <figure class="compare-panel audio-panel after-panel">
            <figcaption><span class="chip after-chip">AFTER</span><span class="chip-sub">proposed upgrade</span></figcaption>
            <div class="audio-body"><div class="audio-glyph">♪</div><div class="audio-info"><strong>{esc(after_name)}</strong><span>{esc(after_desc)}</span><audio controls preload="auto" src="{a}"></audio></div></div>
          </figure>
        </div>
        <p class="toolbar-hint centered">Listen to both, then approve or ask for another pass below.</p>
      </div>'''


def other_ui(kind: str, before_rel: str, after_rel: str, before_name: str, after_name: str, before_desc: str, after_desc: str) -> str:
    if kind in ("image", "audio", "model"):
        return ""
    b, a = quote(before_rel), quote(after_rel)
    return f'''
      <div class="other-ui">
        <div class="side-grid">
          <figure class="compare-panel before-panel"><figcaption><span class="chip before-chip">BEFORE</span></figcaption><div class="file-body"><strong>{esc(before_name)}</strong><span>{esc(before_desc)}</span><a class="btn ghost" href="{b}" download>Download before</a></div></figure>
          <figure class="compare-panel after-panel"><figcaption><span class="chip after-chip">AFTER</span></figcaption><div class="file-body"><strong>{esc(after_name)}</strong><span>{esc(after_desc)}</span><a class="btn ghost" href="{a}" download>Download after</a></div></figure>
        </div>
      </div>'''


def model_ui(
    kind: str,
    before_rel: str,
    preview_rel: str,
    model_rel: str,
    action_rel: str,
    before_name: str,
    preview_name: str,
    model_name: str,
    action_name: str,
    before_desc: str,
    preview_desc: str,
    model_desc: str,
    action_desc: str,
) -> str:
    if kind != "model":
        return ""
    b = quote(before_rel)
    before_fig = f'''
          <figure class="compare-panel before-panel">
            <figcaption><span class="chip before-chip">BEFORE</span><span class="chip-sub">Live game sprite</span><a class="open-link" href="{b}" target="_blank" rel="noopener">open ↗</a></figcaption>
            <a class="stage checker" href="{b}" target="_blank" rel="noopener" title="Open live game sprite full-size"><img src="{b}" alt="Live game sprite: {esc(before_name)}" draggable="false"></a>
            <div class="panel-meta">{esc(before_desc)} <span>· {esc(before_name)}</span></div>
          </figure>'''
    if preview_rel:
        p = quote(preview_rel)
        after_fig = f'''
          <figure class="compare-panel after-panel">
            <figcaption><span class="chip after-chip">AFTER</span><span class="chip-sub">3D candidate — turnaround</span><a class="open-link" href="{p}" target="_blank" rel="noopener">open ↗</a></figcaption>
            <a class="stage checker" href="{p}" target="_blank" rel="noopener" title="Open the 3D candidate turnaround full-size"><img src="{p}" alt="3D candidate turnaround: {esc(preview_name)}" draggable="false"></a>
            <div class="panel-meta">{esc(preview_desc)} <span>· {esc(preview_name)}</span></div>
          </figure>'''
    else:
        after_fig = f'''
          <figure class="compare-panel after-panel">
            <figcaption><span class="chip after-chip">AFTER</span><span class="chip-sub">3D candidate — no preview render attached</span></figcaption>
            <div class="stage model-empty"><div><strong>GLB candidate</strong><br><span>{esc(model_desc or model_name)}</span></div></div>
            <div class="panel-meta">No turnaround preview PNG attached — download the GLB to inspect.</div>
          </figure>'''
    if model_rel:
        m = quote(model_rel)
        model_card = f'''
        <div class="model-file-card">
          <div class="model-file-head">
            <span class="chip after-chip">GLB</span>
            <strong>{esc(model_name)}</strong>
            <span class="model-file-desc">{esc(model_desc)}</span>
          </div>
          <div class="model-file-actions">
            <a class="model-download" href="{m}" download>Download GLB</a>
            <a class="open-link" href="{m}" target="_blank" rel="noopener">open ↗</a>
          </div>
        </div>'''
    else:
        model_card = '''
        <div class="model-file-card model-file-missing">
          <div class="model-file-head"><span class="chip after-chip">GLB</span><strong>No GLB candidate attached</strong></div>
        </div>'''
    action_html = ""
    if action_rel:
        a = quote(action_rel)
        action_html = f'''
        <figure class="action-sheet-figure">
          <figcaption>
            <span class="chip after-chip">ACTION SHEET</span>
            <span class="chip-sub">{esc(action_name)}</span>
            <span class="action-meta">{esc(action_desc)}</span>
            <a class="open-link" href="{a}" target="_blank" rel="noopener">open ↗</a>
          </figcaption>
          <a class="action-sheet-stage" href="{a}" target="_blank" rel="noopener" title="Open action sheet full-size"><img src="{a}" alt="Action sheet: {esc(action_name)}" draggable="false"></a>
        </figure>'''
    return f'''
      <div class="model-ui">
        <div class="compare-toolbar">
          <span class="toolbar-hint">3D model review — live game sprite on the left, candidate GLB turnaround on the right. The action sheet below shows the animation and boss poses.</span>
        </div>
        <div class="side-grid model-grid">
          {before_fig}
          {after_fig}
        </div>
        {model_card}
        {action_html}
      </div>'''


def model_analysis_html(analysis: dict | None) -> str:
    if not isinstance(analysis, dict):
        return ""
    verdict = str(analysis.get("verdict") or "")
    label = esc(str(analysis.get("verdict_label") or verdict.title() or "Model checks"))
    score = esc(str(analysis.get("score", "")))
    summary = esc(str(analysis.get("summary") or ""))
    findings = analysis.get("findings") if isinstance(analysis.get("findings"), list) else []
    items = []
    for f in findings:
        if not isinstance(f, dict):
            continue
        sev = str(f.get("severity") or "low")
        if sev not in ("high", "medium", "low"):
            sev = "low"
        items.append(
            f'<li class="finding sev-{sev}">'
            f'<div class="finding-head"><span class="sev-badge sev-{sev}">{esc(sev)}</span><strong>{esc(str(f.get("title") or f.get("code") or ""))}</strong></div>'
            f'<p>{esc(str(f.get("detail") or ""))}</p>'
            f'<p class="finding-fix"><b>Fix:</b> {esc(str(f.get("fix") or ""))}</p>'
            f'</li>'
        )
    findings_html = f'<ul class="finding-list">{"".join(items)}</ul>' if items else '<p class="muted small">No automated model findings.</p>'
    reco = str(analysis.get("recommendation") or "").strip()
    reco_html = f'<div class="model-reco"><h3>Recommended next step</h3><pre class="reco-text">{esc(reco)}</pre></div>' if reco else ""
    return f'''
      <section class="side-card model-analysis-card" aria-label="Model checks">
        <h2>3D model checks</h2>
        <div class="verdict-row"><span class="verdict-pill verdict-{esc(verdict)}">{label}</span><span class="verdict-score">Score {score}/100</span></div>
        <p class="analysis-summary">{summary}</p>
        {findings_html}
        {reco_html}
      </section>'''


def _pick_model_candidate(folder: Path, review_id: str) -> Path | None:
    if not folder.is_dir():
        return None
    glbs = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in MODEL_EXT), key=lambda p: p.name)
    if not glbs:
        return None
    for p in glbs:
        if p.name.lower() == "after.glb":
            return p
    for p in glbs:
        if p.stem.lower() == review_id.lower():
            return p
    return glbs[0]


def _pick_image_candidate(folder: Path, prefix: str) -> Path | None:
    if not folder.is_dir():
        return None
    images = sorted(
        (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT and p.name.startswith(prefix)),
        key=lambda p: p.name,
    )
    for p in images:
        if p.name.lower() == f"{prefix}.png":
            return p
    return images[0] if images else None


def _pick_action_sheet_candidate(folder: Path) -> Path | None:
    if not folder.is_dir():
        return None
    for p in sorted(folder.iterdir(), key=lambda p: p.name):
        if p.is_file() and p.suffix.lower() in IMAGE_EXT and p.name.lower().startswith("action_sheet"):
            return p
    return None


def decision_badge(decision: str) -> str:
    if decision == "approved":
        return '<span class="hist-badge ok">approved</span>'
    if decision == "improve":
        return '<span class="hist-badge imp">improve requested</span>'
    return '<span class="hist-badge none">no decision</span>'


def history_html(review_root: Path, current_iter: int) -> str:
    items = []
    it_dirs = sorted([p for p in review_root.glob("iter-*") if p.is_dir()], key=lambda p: p.name, reverse=True)
    for d in it_dirs:
        m = re.match(r"iter-(\d+)$", d.name)
        if not m:
            continue
        n = int(m.group(1))
        if n == current_iter:
            continue
        pass_fp = d / "pass.json"
        pass_data = {}
        if pass_fp.exists():
            try:
                pass_data = json.loads(pass_fp.read_text(encoding="utf-8"))
            except Exception:
                pass_data = {}
        decision = ""
        dec_fp = d / "decision.json"
        if dec_fp.exists():
            try:
                decision = str(json.loads(dec_fp.read_text(encoding="utf-8")).get("decision", ""))
            except Exception:
                decision = ""
        note = " ".join(str(pass_data.get("notes", "")).split())
        if len(note) > 120:
            note = note[:117] + "…"
        note_html = f'<p class="hist-note">{esc(note)}</p>' if note else ""
        items.append(
            f'<li><a href="../{d.name}/comparison.html" target="_blank" rel="noopener"><span class="hist-iter">Iteration {n:02d}</span>{decision_badge(decision)}</a>{note_html}</li>'
        )
    if not items:
        return '<p class="muted small">No earlier passes yet — this is the first review iteration.</p>'
    return '<ol class="history-list">' + "".join(items) + "</ol>"


def human_from_iso(iso: str) -> str:
    txt = str(iso or "").strip()
    if not txt:
        return human_time()
    try:
        dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return txt


def _candidate_file(folder: Path, prefix: str) -> Path | None:
    if not folder.is_dir():
        return None
    for p in sorted(folder.iterdir(), key=lambda x: x.name):
        if p.is_file() and p.name.startswith(prefix):
            return p
    return None


def render_review_page(review_root: Path, iter_dir: Path, pass_data: dict, brief_text: str = "") -> Path:
    """Render iter-NN/comparison.html from pass.json + the current review_template.html."""
    rid = str(pass_data.get("review_id") or review_root.name)
    iteration = int(pass_data.get("iteration") or int(iter_dir.name.split("-")[1]))
    title = str(pass_data.get("title") or pass_data.get("review_id") or rid.replace("_", " ").title())
    game_path = str(pass_data.get("game_path") or "").replace("\\", "/").lstrip("/")
    kind = str(pass_data.get("kind") or "image").lower()
    notes = str(pass_data.get("notes") or "")
    created = str(pass_data.get("created_at") or "")
    before_dir = iter_dir / "before"
    after_dir = iter_dir / "after"
    model_file = _pick_model_candidate(after_dir, rid)
    is_model = kind == "model" or model_file is not None or game_path.lower().endswith(".glb")
    model_ui_html = ""
    analysis_html = ""
    image_html = audio_html = other_html = ""
    if is_model:
        kind = "model"
        before_file = _pick_image_candidate(before_dir, "before") or _candidate_file(before_dir, "before")
        preview_file = _pick_image_candidate(after_dir, "after")
        action_file = _pick_action_sheet_candidate(after_dir)
        if not before_file:
            raise FileNotFoundError(f"missing before candidate in {iter_dir}")
        if model_file is None and preview_file is None:
            raise FileNotFoundError(f"missing model/preview candidate in {iter_dir}")
        after_original = str(pass_data.get("after_original") or "")
        before_name = str(pass_data.get("before_original") or before_file.name)
        model_name = after_original if (model_file is not None and after_original.lower().endswith(".glb")) else (
            model_file.name if model_file is not None else (after_original or "model.glb")
        )
        if preview_file is not None:
            if pass_data.get("preview_original"):
                preview_name = str(pass_data.get("preview_original"))
            elif after_original and Path(after_original).suffix.lower() in IMAGE_EXT:
                preview_name = after_original
            else:
                preview_name = preview_file.name
        else:
            preview_name = ""
        action_name = str(pass_data.get("action_sheet_original") or (action_file.name if action_file else ""))
        before_desc = str(pass_data.get("before_desc") or describe_media(before_file))
        preview_desc = str(pass_data.get("preview_desc") or (describe_media(preview_file) if preview_file else ""))
        if pass_data.get("model_desc"):
            model_desc = str(pass_data.get("model_desc"))
        elif pass_data.get("after_desc") and after_original.lower().endswith(".glb"):
            model_desc = str(pass_data.get("after_desc"))
        else:
            model_desc = describe_media(model_file) if model_file else ""
        action_desc = str(pass_data.get("action_sheet_desc") or (describe_media(action_file) if action_file else ""))
        before_rel = f"before/{before_file.name}"
        preview_rel = f"after/{preview_file.name}" if preview_file else ""
        model_rel = f"after/{model_file.name}" if model_file else ""
        action_rel = f"after/{action_file.name}" if action_file else ""
        after_name = model_name
        after_desc = model_desc
        after_rel = preview_rel or model_rel
        model_ui_html = model_ui(
            "model", before_rel, preview_rel, model_rel, action_rel,
            before_name, preview_name, model_name, action_name,
            before_desc, preview_desc, model_desc, action_desc,
        )
        try:
            import review_analysis

            review_stub = {
                "id": rid, "title": title, "game_path": game_path, "kind": "model",
                "status": "awaiting-approval", "latest_iteration": iteration, "notes": notes,
                "after_url": preview_rel or model_rel, "before_url": before_rel,
                "model_url": model_rel, "preview_url": preview_rel,
                "action_sheet_url": action_rel, "after_original": model_name,
            }
            analysis = review_analysis.analyze_review(ROOT / "art_src", review_stub, use_cache=True)
        except Exception:
            analysis = None
        analysis_html = model_analysis_html(analysis)
    else:
        before_file = _candidate_file(before_dir, "before")
        after_file = _candidate_file(after_dir, "after")
        if not before_file or not after_file:
            raise FileNotFoundError(f"missing before/after candidate in {iter_dir}")
        before_name = str(pass_data.get("before_original") or before_file.name)
        after_name = str(pass_data.get("after_original") or after_file.name)
        before_desc = str(pass_data.get("before_desc") or describe_media(before_file))
        after_desc = str(pass_data.get("after_desc") or describe_media(after_file))
        before_rel = f"before/{before_file.name}"
        after_rel = f"after/{after_file.name}"
        image_html = image_ui(kind, before_rel, after_rel, before_name, after_name, before_desc, after_desc)
        audio_html = audio_ui(kind, before_rel, after_rel, before_name, after_name, before_desc, after_desc)
        other_html = other_ui(kind, before_rel, after_rel, before_name, after_name, before_desc, after_desc)
    config = {
        "review_id": rid, "iteration": iteration, "title": title, "game_path": game_path, "kind": kind,
        "api_fallback": f"http://127.0.0.1:{REVIEW_PORT}",
    }
    notes_html = esc(notes).replace("\n", "<br>") if notes else '<span class="muted">No change notes were provided for this pass.</span>'
    brief_block = ""
    if brief_text.strip():
        brief_block = (
            '<section class="side-card brief-card"><h2>Original brief</h2>'
            f'<pre class="brief-text">{esc(brief_text.strip())}</pre></section>'
        )
    template = (ROOT / "tools" / "review_template.html").read_text(encoding="utf-8")
    tokens = {
        "__PAGE_TITLE__": esc(f"{title} · Iteration {iteration:02d} — 0xTREAM Asset Review"),
        "__TITLE__": esc(title),
        "__REVIEW_ID__": esc(rid),
        "__ITERATION__": str(iteration),
        "__ITERATION_PAD__": f"{iteration:02d}",
        "__GAME_PATH__": esc(game_path),
        "__CREATED__": esc(human_from_iso(created)),
        "__KIND__": esc(kind),
        "__BEFORE_ORIGINAL__": esc(before_name),
        "__AFTER_ORIGINAL__": esc(after_name),
        "__NOTES_HTML__": notes_html,
        "__BRIEF_BLOCK__": brief_block,
        "__IMAGE_UI__": image_html,
        "__AUDIO_UI__": audio_html,
        "__OTHER_UI__": other_html,
        "__MODEL_UI__": model_ui_html,
        "__MODEL_ANALYSIS__": analysis_html,
        "__HISTORY_HTML__": history_html(review_root, iteration),
        "__CONFIG_JSON__": json.dumps(config).replace("</", "<\\/"),
    }
    for k, v in tokens.items():
        template = template.replace(k, v)
    out_fp = iter_dir / "comparison.html"
    out_fp.write_text(template, encoding="utf-8")
    return out_fp


def refresh_existing_pages() -> int:
    """Re-render every existing comparison.html with the current review_template.html."""
    reviews_root = ROOT / "art_src" / "reviews"
    refreshed = 0
    if not reviews_root.is_dir():
        return 0
    for review_root in sorted(p for p in reviews_root.iterdir() if p.is_dir()):
        brief_fp = review_root / "brief.md"
        brief_text = brief_fp.read_text(encoding="utf-8", errors="replace") if brief_fp.exists() else ""
        meta = {}
        meta_fp = review_root / "meta.json"
        if meta_fp.exists():
            try:
                meta = json.loads(meta_fp.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        for iter_dir in sorted(p for p in review_root.glob("iter-*") if p.is_dir()):
            pass_fp = iter_dir / "pass.json"
            if not pass_fp.exists():
                continue
            try:
                pass_data = json.loads(pass_fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            # Fill gaps from meta.json for older passes.
            pass_data.setdefault("review_id", review_root.name)
            pass_data.setdefault("iteration", int(iter_dir.name.split("-")[1]))
            if not pass_data.get("title"):
                pass_data["title"] = meta.get("title") or review_root.name.replace("_", " ").title()
            if not pass_data.get("game_path"):
                pass_data["game_path"] = meta.get("game_path") or ""
            if not pass_data.get("kind"):
                pass_data["kind"] = meta.get("kind") or "image"
            try:
                render_review_page(review_root, iter_dir, pass_data, brief_text)
                refreshed += 1
            except Exception as exc:
                print(f"WARNING: could not refresh {iter_dir}: {exc}", file=sys.stderr)
    return refreshed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build an asset before/after review page")
    ap.add_argument("--id", default=None, help="Review id, lowercase letters/numbers/_/- (e.g. janitor_mop)")
    ap.add_argument("--title", default=None, help="Human title of this review")
    ap.add_argument("--game-path", default=None, help="Asset path inside assets/, e.g. sprites/janitor.png")
    ap.add_argument("--before", default=None, help="Before file (defaults to live asset at assets/<game-path>)")
    ap.add_argument("--after", default=None, help="Candidate upgrade file for this iteration (.glb for model reviews)")
    ap.add_argument("--preview", default=None, help="Model reviews: optional preview/turnaround PNG stored as after/after.png")
    ap.add_argument("--action-sheet", default=None, help="Model reviews: optional action-sheet PNG stored as after/action_sheet.png")
    ap.add_argument("--notes", default="", help="What changed in this pass")
    ap.add_argument("--brief-file", default=None, help="Optional markdown/text brief attached to the review")
    ap.add_argument("--kind", choices=["auto", "image", "audio", "model", "other"], default="auto")
    ap.add_argument("--iteration", type=int, default=None, help="Iteration number (default: next available)")
    ap.add_argument("--agent", default="OpenCode agent", help="Agent signature recorded in the asset's signed work log (e.g. \"OpenCode · DeepSeek V4.1 Flash\")")
    ap.add_argument("--refresh-existing", action="store_true", help="Re-render all existing comparison.html pages from the current review_template.html (keeps candidates, notes and decisions)")
    args = ap.parse_args(argv)

    if args.refresh_existing:
        count = refresh_existing_pages()
        print(f"REFRESHED {count} comparison page(s) with tools/review_template.html")
        return 0
    if not args.id:
        print("ERROR: --id is required (or use --refresh-existing)", file=sys.stderr)
        return 2
    if not args.game_path:
        print("ERROR: --game-path is required", file=sys.stderr)
        return 2
    if not args.after:
        print("ERROR: --after is required", file=sys.stderr)
        return 2

    if not REVIEW_ID_RE.match(args.id):
        print("ERROR: --id must match ^[a-z0-9][a-z0-9_-]{0,63}$", file=sys.stderr)
        return 2
    game_path = args.game_path.replace("\\", "/").lstrip("/")
    if ".." in Path(game_path).parts:
        print("ERROR: --game-path must be relative inside assets/", file=sys.stderr)
        return 2
    after_src = Path(args.after)
    if not after_src.exists():
        print(f"ERROR: after file not found: {after_src}", file=sys.stderr)
        return 2
    live_target = ROOT / "assets" / game_path
    new_asset = not live_target.exists()
    before_src = Path(args.before) if args.before else live_target
    if not before_src.exists():
        print(f"ERROR: before file not found: {before_src} (pass --before explicitly)", file=sys.stderr)
        return 2
    if new_asset and args.before is None:
        print(f"ERROR: assets/{game_path} does not exist yet (new asset) — pass --before with a reference file", file=sys.stderr)
        return 2

    kind = args.kind
    if kind == "auto":
        ext = after_src.suffix.lower()
        kind = "image" if ext in IMAGE_EXT else ("audio" if ext in AUDIO_EXT else ("model" if ext in MODEL_EXT else "other"))

    preview_src = Path(args.preview) if args.preview else None
    action_src = Path(args.action_sheet) if args.action_sheet else None
    if kind == "model":
        if after_src.suffix.lower() not in MODEL_EXT:
            print(f"ERROR: model reviews need a .glb candidate (got {after_src.name}); pass the preview with --preview instead.", file=sys.stderr)
            return 2
        if before_src.suffix.lower() not in IMAGE_EXT:
            print(f"ERROR: model reviews need --before as a sprite PNG for the live game sprite comparison (got {before_src.name}).", file=sys.stderr)
            return 2
    elif preview_src is not None or action_src is not None:
        print("ERROR: --preview and --action-sheet are only supported for model reviews (.glb / --kind model).", file=sys.stderr)
        return 2
    for label, src in (("preview", preview_src), ("action-sheet", action_src)):
        if src is None:
            continue
        if not src.exists():
            print(f"ERROR: {label} file not found: {src}", file=sys.stderr)
            return 2
        if src.suffix.lower() != ".png":
            print(f"ERROR: --{label} must be a PNG (got {src.name})", file=sys.stderr)
            return 2

    review_root = ROOT / "art_src" / "reviews" / args.id
    review_root.mkdir(parents=True, exist_ok=True)
    existing = []
    for p in review_root.glob("iter-*"):
        m = re.match(r"iter-(\d+)$", p.name)
        if p.is_dir() and m:
            existing.append(int(m.group(1)))
    iteration = args.iteration if args.iteration is not None else (max(existing) + 1 if existing else 1)
    if not (1 <= iteration <= 999):
        print("ERROR: iteration must be 1..999", file=sys.stderr)
        return 2
    iter_dir = review_root / f"iter-{iteration:02d}"
    if iter_dir.exists() and any(iter_dir.iterdir()):
        print(f"ERROR: {iter_dir} already exists. Omit --iteration to create the next pass automatically.", file=sys.stderr)
        return 2
    (iter_dir / "before").mkdir(parents=True, exist_ok=True)
    (iter_dir / "after").mkdir(parents=True, exist_ok=True)

    before_ext = before_src.suffix.lower() or ".bin"
    after_ext = after_src.suffix.lower() or ".bin"
    before_name = f"before{before_ext}"
    after_name = f"after{after_ext}"
    before_dst = iter_dir / "before" / before_name
    after_dst = iter_dir / "after" / after_name
    shutil.copy2(before_src, before_dst)
    shutil.copy2(after_src, after_dst)
    preview_dst = None
    action_dst = None
    if kind == "model":
        if preview_src is not None:
            preview_dst = iter_dir / "after" / "after.png"
            shutil.copy2(preview_src, preview_dst)
        if action_src is not None:
            action_dst = iter_dir / "after" / "action_sheet.png"
            shutil.copy2(action_src, action_dst)

    # Brief handling
    brief_text = ""
    brief_src = Path(args.brief_file) if args.brief_file else None
    brief_dst = review_root / "brief.md"
    if brief_src and brief_src.exists():
        brief_text = brief_src.read_text(encoding="utf-8", errors="replace").strip()
        brief_dst.write_text(brief_text + "\n", encoding="utf-8")
    elif brief_dst.exists():
        brief_text = brief_dst.read_text(encoding="utf-8", errors="replace").strip()

    # meta / history
    meta_fp = review_root / "meta.json"
    meta = {}
    if meta_fp.exists():
        try:
            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    title = args.title or meta.get("title") or args.id.replace("_", " ").title()
    created = now_iso()
    human = human_time()
    notes = (args.notes or "").strip()
    pass_data = {
        "review_id": args.id, "iteration": iteration, "title": title, "game_path": game_path, "kind": kind,
        "created_at": created, "notes": notes, "agent": args.agent,
        "before_original": before_src.name, "after_original": after_src.name,
        "before_desc": describe_media(before_dst), "after_desc": describe_media(after_dst),
        "new_asset": new_asset,
    }
    if kind == "model":
        pass_data["preview_original"] = preview_src.name if preview_src is not None else ""
        pass_data["preview_desc"] = describe_media(preview_dst) if preview_dst is not None else ""
        pass_data["action_sheet_original"] = action_src.name if action_src is not None else ""
        pass_data["action_sheet_desc"] = describe_media(action_dst) if action_dst is not None else ""
    (iter_dir / "pass.json").write_text(json.dumps(pass_data, indent=2, ensure_ascii=False), encoding="utf-8")
    meta.setdefault("review_id", args.id)
    meta["title"] = title
    meta["game_path"] = game_path
    meta["kind"] = kind
    meta["new_asset"] = bool(new_asset or meta.get("new_asset"))
    meta.setdefault("created_at", created)
    meta["updated_at"] = created
    meta.setdefault("iterations", {})
    iter_entry = {
        "iteration": iteration, "created_at": created, "notes": notes, "kind": kind, "agent": args.agent,
        "after": f"{iter_dir.name}/after/{after_name}", "before": f"{iter_dir.name}/before/{before_name}",
    }
    if kind == "model":
        iter_entry["preview"] = f"{iter_dir.name}/after/after.png" if preview_dst is not None else ""
        iter_entry["action_sheet"] = f"{iter_dir.name}/after/action_sheet.png" if action_dst is not None else ""
    meta["iterations"][f"{iteration:02d}"] = iter_entry
    meta_fp.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    out_fp = render_review_page(review_root, iter_dir, pass_data, brief_text)

    local_rel = out_fp.relative_to(ROOT / "art_src").as_posix()
    url = f"http://127.0.0.1:{REVIEW_PORT}/{local_rel}"
    print(f"REVIEW_READY id={args.id} iteration={iteration:02d} kind={kind}")
    print(f"FILE {out_fp}")
    print(f"URL  {url}")
    print(f"GAME_BEFORE {before_src}")
    print(f"CANDIDATE   {after_dst}")
    if preview_dst is not None:
        print(f"PREVIEW     {preview_dst}")
    if action_dst is not None:
        print(f"ACTION_SHEET {action_dst}")

    # Signed work log: every review pass is recorded in the asset's own log, then the
    # overview is rebuilt so the detail view shows it. Never duplicate assets in the overview.
    one_line = " ".join(notes.split()) if notes else ""
    log_summary = f"Iteration {iteration:02d}: {one_line}" if one_line else f"Created review candidate — iteration {iteration:02d}"
    if len(log_summary) > 390:
        log_summary = log_summary[:386].rstrip() + "…"
    log_detail = notes
    if brief_text:
        log_detail = (log_detail + "\n\nBrief:\n" + brief_text).strip() if log_detail else "Brief:\n" + brief_text
    try:
        rel, log_fp, entry = asset_log.append_entry(
            game_path,
            agent=args.agent,
            action="proposal",
            summary=log_summary,
            detail=log_detail,
            files=[f"assets/{game_path}", f"art_src/{local_rel}"],
            review=local_rel,
            must_exist=not new_asset,  # new assets are logged before they land in game_assets
        )
        print(f"LOGGED {rel} · proposal · {entry['agent']} -> {log_fp.relative_to(ROOT)}")
        asset_log.rebuild_overview()
    except Exception as exc:
        print(f"WARNING: could not write signed asset log / rebuild overview: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
