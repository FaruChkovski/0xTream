#!/usr/bin/env python3
"""Tiny localhost server for 0xtream's Asset Overview + before/after review pages.

Human-friendly entry points:
    GET  /                       -> serves art_src/asset_overview.html (the Asset Overview)
    GET  /overview               -> same Asset Overview
    GET  /assets                 -> same Asset Overview
    GET  /approvals              -> redirects to the Asset Overview Pending approvals view
    GET  /project                -> serves art_src/project_overview.html (what we have & what's coming soon)
    GET  /roadmap                -> alias of /project
    GET  /reviews/<id>/          -> redirects to the latest comparison.html for that review
    GET  /reviews/<id>/iter-NN/comparison.html  -> the review page itself
    GET  /demo/                  -> serves the exported playable web build from builds/web/

Review API:
    POST /api/decision   {review_id, iteration, decision: "approved"|"improve", comment}
    GET  /api/decision?review_id=...&iteration=N
    GET  /api/reviews    -> pending approvals snapshot (reviews + counts + magic-wand analysis)
    GET  /api/recommendations[?refresh=1] -> fresh "recommended improvement" per pending review
    GET  /api/demo       -> web demo availability for the "Launch demo test" button
    GET  /api/health

Decisions are written to art_src/reviews/<review_id>/iter-NN/decision.json.
Runs on 127.0.0.1 only.

    python tools/review_server.py --port 8770
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_analysis  # noqa: E402
import review_status  # noqa: E402

REVIEW_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ALLOWED_DECISIONS = ("approved", "improve")
MAX_BODY = 256 * 1024
MAX_COMMENT = 8000


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def valid_iteration(v) -> int | None:
    try:
        n = int(v)
    except Exception:
        return None
    return n if 1 <= n <= 999 else None


class ReviewHTTPServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets several processes bind the same port and split requests
    # between old and new servers; keep the bind exclusive there so a stale server fails loudly.
    allow_reuse_address = os.name != "nt"


class ReviewHandler(SimpleHTTPRequestHandler):
    server_version = "0xtreamReview/1.0"

    # -- helpers ---------------------------------------------------------
    @property
    def review_root(self) -> Path:
        return self.server.review_root  # type: ignore[attr-defined]

    @property
    def demo_root(self) -> Path:
        return self.server.demo_root  # type: ignore[attr-defined]

    def translate_path(self, path):
        """/demo/... is served from the exported web build (builds/web), everything else from art_src."""
        parsed = urlparse(path)
        req_path = unquote(parsed.path)
        if req_path == "/demo" or req_path.startswith("/demo/"):
            root = self.demo_root.resolve()
            rel = req_path[len("/demo"):].lstrip("/")
            candidate = (root / rel).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                return str(root / "__path_outside_demo_root__")
            return str(candidate)
        return super().translate_path(path)

    def demo_status(self) -> dict:
        root = self.demo_root
        required = ("index.html", "index.js", "index.wasm", "index.pck")
        missing = [name for name in required if not (root / name).is_file()]
        available = not missing
        info = {
            "ok": True,
            "available": available,
            "url": "/demo/" if available else None,
            "root": str(root),
            "missing": missing,
        }
        index = root / "index.html"
        if index.is_file():
            st = index.stat()
            info["index_size"] = st.st_size
            info["built_at"] = datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return info

    def log_message(self, fmt, *args):
        print(f"[review-server] {self.address_string()} {fmt % args}", flush=True)

    def end_headers(self):
        path = urlparse(self.path).path
        if path.startswith("/api/") or path.endswith(".html") or path.endswith(".json"):
            self.send_header("Cache-Control", "no-store")
        if path.startswith("/api/"):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            # Allow a published HTTPS page (GitHub Pages) to vote via this local server.
            self.send_header("Access-Control-Allow-Private-Network", "true")
        super().end_headers()

    def send_json(self, obj, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def decision_path(self, review_id: str, iteration: int) -> Path:
        return self.review_root / "reviews" / review_id / f"iter-{iteration:02d}" / "decision.json"

    def _serve_page(self, fp: Path, missing_msg: str) -> None:
        if fp.is_file():
            data = fp.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
            return
        self.send_error(404, missing_msg)

    # -- GET -------------------------------------------------------------
    def do_OPTIONS(self):
        if urlparse(self.path).path.startswith("/api/"):
            self.send_response(204)
            self.end_headers()
        else:
            self.send_error(404)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            self.send_json({"ok": True, "service": "0xtream-review-server", "root": str(self.review_root), "time": now_iso()})
            return
        if path == "/api/reviews":
            payload = review_status.collect_reviews(self.review_root)
            review_analysis.enrich_payload(self.review_root, payload)
            payload["ok"] = True
            self.send_json(payload)
            return
        if path == "/api/recommendations":
            q = parse_qs(parsed.query)
            refresh = (q.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            payload = review_analysis.analyze_pending(self.review_root, use_cache=not refresh)
            payload["ok"] = True
            self.send_json(payload)
            return
        if path == "/api/demo":
            self.send_json(self.demo_status())
            return
        if path == "/api/decision":
            q = parse_qs(parsed.query)
            rid = (q.get("review_id") or [""])[0]
            it = valid_iteration((q.get("iteration") or [""])[0])
            if not REVIEW_ID_RE.match(rid or "") or it is None:
                self.send_json({"ok": False, "error": "invalid review_id or iteration"}, 400)
                return
            fp = self.decision_path(rid, it)
            if fp.exists():
                try:
                    self.send_json({"ok": True, "decision": json.loads(fp.read_text(encoding="utf-8"))})
                except Exception as exc:
                    self.send_json({"ok": False, "error": f"could not read decision: {exc}"}, 500)
            else:
                self.send_json({"ok": True, "decision": None})
            return
        # Playable web demo launcher: /demo/ serves the exported builds/web build.
        if path == "/demo":
            self.send_response(302)
            self.send_header("Location", "/demo/")
            self.end_headers()
            return
        if path.startswith("/demo/"):
            status = self.demo_status()
            if not status["available"]:
                self.send_error(404, "web demo build not found in builds/web (missing: " + ", ".join(status["missing"]) + "). Run the Web export first.")
                return
            if path == "/demo/":
                overview = self.demo_root / "index.html"
                data = overview.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                return
            super().do_GET()
            return
        # Friendly presentation links: the root URL opens the Asset Overview directly.
        if path in ("/", "/overview", "/overview/", "/assets", "/assets/"):
            self._serve_page(self.review_root / "asset_overview.html", "asset_overview.html not found - run tools/build_asset_overview.py first")
            return
        if path in ("/approvals", "/approvals/"):
            self.send_response(302)
            self.send_header("Location", "/asset_overview.html#approvals")
            self.end_headers()
            return
        if path in ("/project", "/roadmap"):
            self._serve_page(self.review_root / "project_overview.html", "project_overview.html not found - run tools/build_asset_overview.py first")
            return
        if path in ("/project/", "/roadmap/"):
            # Redirect to the no-trailing-slash URL so relative links resolve from art_src root.
            self.send_response(302)
            self.send_header("Location", "/project" if path.startswith("/project") else "/roadmap")
            self.end_headers()
            return
        # Friendly review links: /reviews/<id>/ opens the newest iteration.
        m = re.match(r"^/reviews/([a-z0-9][a-z0-9_-]{0,63})/?$", path)
        if m:
            rid = m.group(1)
            base = self.review_root / "reviews" / rid
            iters = sorted(
                [p for p in base.glob("iter-*") if p.is_dir() and (p / "comparison.html").is_file()],
                key=lambda p: int(p.name.split("-")[1]),
                reverse=True,
            ) if base.is_dir() else []
            if iters:
                self.send_response(302)
                self.send_header("Location", f"/reviews/{rid}/{iters[0].name}/comparison.html")
                self.end_headers()
                return
            self.send_error(404, f"no review page found for '{rid}'")
            return
        # static files from art_src
        super().do_GET()

    # -- POST ------------------------------------------------------------
    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/decision":
            self.send_json({"ok": False, "error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except Exception:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self.send_json({"ok": False, "error": "empty or oversized body"}, 400)
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:
            self.send_json({"ok": False, "error": f"invalid JSON: {exc}"}, 400)
            return
        if not isinstance(payload, dict):
            self.send_json({"ok": False, "error": "body must be a JSON object"}, 400)
            return
        rid = str(payload.get("review_id", ""))
        it = valid_iteration(payload.get("iteration"))
        decision = str(payload.get("decision", ""))
        comment = str(payload.get("comment", "") or "").strip()
        if not REVIEW_ID_RE.match(rid) or it is None:
            self.send_json({"ok": False, "error": "invalid review_id or iteration"}, 400)
            return
        if decision not in ALLOWED_DECISIONS:
            self.send_json({"ok": False, "error": "decision must be 'approved' or 'improve'"}, 400)
            return
        if len(comment) > MAX_COMMENT:
            comment = comment[:MAX_COMMENT]
        source = str(payload.get("source", "") or "").strip()
        if source not in ("review-page", "overview-quick-vote", "magic-wand"):
            source = "review-page"
        fp = self.decision_path(rid, it)
        if not fp.parent.is_dir():
            self.send_json({"ok": False, "error": f"review iteration folder does not exist: {fp.parent}"}, 404)
            return
        record = {
            "review_id": rid,
            "iteration": it,
            "decision": decision,
            "comment": comment,
            "created_at": now_iso(),
            "source": source,
        }
        tmp = fp.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, fp)
        except Exception as exc:
            self.send_json({"ok": False, "error": f"could not save decision: {exc}"}, 500)
            return
        # keep a compact log for convenience
        try:
            log = self.review_root / "reviews" / rid / "decisions.log"
            existing = log.read_text(encoding="utf-8") if log.exists() else ""
            existing += f"{record['created_at']} iter-{it:02d} {decision}" + (f": {comment}" if comment else "") + "\n"
            log.write_text(existing, encoding="utf-8")
        except Exception:
            pass
        print(f"[review-server] DECISION review={rid} iter={it:02d} -> {decision}" + (f" | {comment[:160]}" if comment else ""), flush=True)
        self.send_json({"ok": True, "decision": record, "saved": str(fp.relative_to(self.review_root)).replace("\\", "/")})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="0xtream review decision server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--root", default=str(ROOT / "art_src"), help="Directory to serve (default: art_src)")
    ap.add_argument("--demo-root", default=str(ROOT / "builds" / "web"), help="Exported web demo folder served at /demo/ (default: builds/web)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    (root / "reviews").mkdir(parents=True, exist_ok=True)
    handler = functools.partial(ReviewHandler, directory=str(root))
    try:
        httpd = ReviewHTTPServer((args.host, args.port), handler)
    except OSError as exc:
        print(f"[review-server] could not bind {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1
    httpd.review_root = root  # type: ignore[attr-defined]
    httpd.demo_root = Path(args.demo_root).resolve()  # type: ignore[attr-defined]
    # Keep the handler's directory pointed at art_src for static requests.
    ReviewHandler.extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".json": "application/json",
        ".wasm": "application/wasm",
        ".pck": "application/octet-stream",
    }
    state_file = root / "reviews" / ".server.json"
    try:
        state_file.write_text(json.dumps({"host": args.host, "port": args.port, "root": str(root), "pid": os.getpid(), "started_at": now_iso()}, indent=2), encoding="utf-8")
    except Exception:
        pass
    print(f"[review-server] listening on http://{args.host}:{args.port}  root={root}", flush=True)
    print("[review-server] POST /api/decision writes art_src/reviews/<id>/iter-NN/decision.json", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
