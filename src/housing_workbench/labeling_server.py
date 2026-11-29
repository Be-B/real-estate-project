"""Token-gated local API for blind human labeling inside the presentation web.

Each annotator gets a personal token bound to one (domain, annotator) sheet. The server reads
and writes only ``<root>/<domain>/sheet_annotator_<X>.csv`` and the README guide; it never opens
``key.csv``. Sheet text never leaves this process except in that annotator's own session.

    python -m housing_workbench.labeling_server tokens   # print the four personal links
    python -m housing_workbench.labeling_server serve    # 127.0.0.1:5174, proxied by Vite
"""

from __future__ import annotations

import argparse
import csv
import hmac
import io
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DEFAULT_ROOT = Path("data/processed/labeling-v1")
DEFAULT_BASE_URL = "http://100.81.39.3:5173"
# Same vocabularies as news_sentiment.VOCABULARY (kept here to avoid importing pandas/numpy).
VOCABULARY = {"news": ("상승", "하락", "중립"), "youtube": ("긍정", "부정", "중립")}
ANNOTATORS = ("A", "B")
SHEET_COLUMNS = ["item_id", "text", "label"]
BOM = "﻿"
MAX_BODY = 4096

_write_lock = threading.Lock()


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def sheet_path(root: Path, domain: str, annotator: str) -> Path:
    if domain not in VOCABULARY or annotator not in ANNOTATORS:
        raise ValueError("unknown sheet")
    return root / domain / f"sheet_annotator_{annotator}.csv"


# ---------------------------------------------------------------- tokens


def generate_tokens(path: Path) -> dict:
    """Write one fresh token per (domain, annotator); the file is owner-readable only."""
    tokens = {
        secrets.token_urlsafe(24): {"domain": domain, "annotator": annotator}
        for domain in VOCABULARY
        for annotator in ANNOTATORS
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump({"tokens": tokens}, handle, ensure_ascii=False, indent=2)
    return tokens


def load_tokens(path: Path) -> dict[str, dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))["tokens"]
    tokens = {}
    for token, owner in raw.items():
        # Only whitelisted sheets can ever be reached through a token.
        if owner.get("domain") in VOCABULARY and owner.get("annotator") in ANNOTATORS:
            tokens[str(token)] = {"domain": owner["domain"], "annotator": owner["annotator"]}
    return tokens


def resolve_token(tokens: dict[str, dict], candidate: object) -> dict | None:
    if not isinstance(candidate, str) or not candidate:
        return None
    found = None
    for token, owner in tokens.items():
        if hmac.compare_digest(token.encode(), candidate.encode()):
            found = owner
    return found


# ---------------------------------------------------------------- sheets


def _read_sheet(path: Path) -> tuple[bool, str, list[list[str]]]:
    """Return (has_bom, line_terminator, rows) with rows[0] the header."""
    raw = path.read_bytes().decode("utf-8")
    has_bom = raw.startswith(BOM)
    text = raw[1:] if has_bom else raw
    first_break = text.find("\n")
    terminator = "\r\n" if first_break > 0 and text[first_break - 1] == "\r" else "\n"
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows or not set(SHEET_COLUMNS) <= set(rows[0]):
        raise ValueError("sheet header")
    return has_bom, terminator, rows


def read_items(path: Path) -> list[dict]:
    _, _, rows = _read_sheet(path)
    header = rows[0]
    idx = {name: header.index(name) for name in SHEET_COLUMNS}
    items = []
    for row in rows[1:]:
        cells = row + [""] * (len(header) - len(row))
        items.append({name: cells[i] for name, i in idx.items()})
    return items


def write_label(path: Path, item_id: str, label: str) -> None:
    """Set one label cell and atomically replace the sheet, preserving every other byte."""
    has_bom, terminator, rows = _read_sheet(path)
    header = rows[0]
    id_col, label_col = header.index("item_id"), header.index("label")
    matches = [row for row in rows[1:] if len(row) > id_col and row[id_col] == item_id]
    if len(matches) != 1:
        raise ApiError(HTTPStatus.NOT_FOUND, "이 시트에 없는 항목입니다.")
    row = matches[0]
    row.extend([""] * (len(header) - len(row)))
    row[label_col] = label
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator=terminator).writerows(rows)
    payload = ((BOM if has_bom else "") + buffer.getvalue()).encode("utf-8")
    fd, tmp = tempfile.mkstemp(prefix=".labeling-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def append_audit(path: Path, owner: dict, item_id: str, label: str) -> None:
    record = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "domain": owner["domain"],
        "annotator": owner["annotator"],
        "item_id": item_id,
        "label": label,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_guide(path: Path) -> dict:
    """Judging rules and the (synthetic) example table from the README; no sheet content."""
    rules: list[str] = []
    examples: list[dict] = []
    if not path.exists():
        return {"rules": rules, "examples": examples}
    section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:]
        elif section.startswith("판단 기준") and line.startswith("- "):
            rules.append(line[2:].replace("**", ""))
        elif section.startswith("판단 기준") and rules and line.startswith("  ") and line.strip():
            rules[-1] += " " + line.strip().replace("**", "")  # wrapped bullet
        elif section.startswith("예시") and line.startswith("|") and "---" not in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) == 2 and cells[1] != "라벨":
                examples.append({"text": cells[0], "label": cells[1]})
    return {"rules": rules, "examples": examples}


# ---------------------------------------------------------------- HTTP


class LabelingApp:
    def __init__(self, root: Path, tokens: dict[str, dict], audit: Path) -> None:
        self.root = root
        self.tokens = tokens
        self.audit = audit

    def owner(self, token: object) -> dict:
        owner = resolve_token(self.tokens, token)
        if owner is None:
            raise ApiError(HTTPStatus.UNAUTHORIZED, "유효하지 않은 라벨링 링크입니다.")
        return owner

    def session(self, token: object) -> dict:
        owner = self.owner(token)
        domain, annotator = owner["domain"], owner["annotator"]
        items = read_items(sheet_path(self.root, domain, annotator))
        labeled = sum(1 for item in items if item["label"].strip())
        return {
            "domain": domain,
            "annotator": annotator,
            "labels": list(VOCABULARY[domain]),
            "guide": read_guide(self.root / domain / "README_라벨링.md"),
            "items": items,
            "progress": {"labeled": labeled, "total": len(items)},
        }

    def label(self, body: object) -> dict:
        if not isinstance(body, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "요청 형식이 올바르지 않습니다.")
        owner = self.owner(body.get("token"))
        item_id, label = body.get("item_id"), body.get("label")
        if not isinstance(item_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", item_id):
            raise ApiError(HTTPStatus.BAD_REQUEST, "항목 번호가 올바르지 않습니다.")
        if label not in VOCABULARY[owner["domain"]]:
            raise ApiError(
                HTTPStatus.BAD_REQUEST,
                "허용하지 않는 라벨입니다: " + "/".join(VOCABULARY[owner["domain"]]),
            )
        path = sheet_path(self.root, owner["domain"], owner["annotator"])
        with _write_lock:
            write_label(path, item_id, label)
            append_audit(self.audit, owner, item_id, label)
            items = read_items(path)
        labeled = sum(1 for item in items if item["label"].strip())
        return {
            "ok": True,
            "item_id": item_id,
            "label": label,
            "progress": {"labeled": labeled, "total": len(items)},
        }


def make_handler(app: LabelingApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "labeling"
        sys_version = ""

        def _send(self, status: HTTPStatus, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _run(self, action) -> None:
            try:
                self._send(HTTPStatus.OK, action())
            except ApiError as error:
                self._send(error.status, {"error": error.message})
            except Exception as error:  # never leak a traceback or sheet content to the client
                sys.stderr.write(f"labeling_server: {type(error).__name__}\n")
                self._send(
                    HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "서버에서 처리하지 못했습니다."}
                )

        def do_GET(self) -> None:  # noqa: N802
            url = urlsplit(self.path)
            if url.path != "/api/labeling/session":
                self._send(HTTPStatus.NOT_FOUND, {"error": "없는 주소입니다."})
                return
            token = parse_qs(url.query).get("token", [""])[0]
            self._run(lambda: app.session(token))

        def do_POST(self) -> None:  # noqa: N802
            if urlsplit(self.path).path != "/api/labeling/label":
                self._send(HTTPStatus.NOT_FOUND, {"error": "없는 주소입니다."})
                return

            def action() -> dict:
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = -1
                if length <= 0 or length > MAX_BODY:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "요청 형식이 올바르지 않습니다.")
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise ApiError(
                        HTTPStatus.BAD_REQUEST, "요청 형식이 올바르지 않습니다."
                    ) from error
                return app.label(body)

            self._run(action)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            # The default line includes the query string (the token); log method + path only.
            sys.stderr.write(
                f"{self.log_date_time_string()} {self.command} {urlsplit(self.path).path} "
                f"{args[1] if len(args) > 1 else ''}\n"
            )

    return Handler


def make_server(app: LabelingApp, host: str, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(app))


# ---------------------------------------------------------------- CLI


def _tokens(args: argparse.Namespace) -> None:
    path = args.tokens or args.root / "tokens.json"
    if args.regenerate or not path.exists():
        generate_tokens(path)
        print(f"새 토큰을 만들었습니다: {path}")
    names = {"news": "뉴스 제목", "youtube": "YouTube 댓글"}
    entries = sorted(
        load_tokens(path).items(), key=lambda kv: (kv[1]["domain"], kv[1]["annotator"])
    )
    for token, owner in entries:
        label = f"{names[owner['domain']]} · 평가자 {owner['annotator']}"
        print(f"{label}: {args.base_url.rstrip('/')}/#/label?t={token}")


def _serve(args: argparse.Namespace) -> None:
    path = args.tokens or args.root / "tokens.json"
    if not path.exists():
        raise FileNotFoundError(f"토큰 파일이 없습니다. 먼저 tokens 명령을 실행하세요: {path}")
    audit = args.audit or args.root / "label_audit.jsonl"
    app = LabelingApp(args.root, load_tokens(path), audit)
    server = make_server(app, args.host, args.port)
    print(f"라벨링 API: http://{args.host}:{args.port} (시트 폴더 {args.root})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m housing_workbench.labeling_server")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--tokens", type=Path, help="기본값: <root>/tokens.json")
    commands = parser.add_subparsers(dest="command", required=True)
    tokens = commands.add_parser("tokens", help="개인 링크 4개를 출력합니다(처음이면 토큰 생성).")
    tokens.add_argument("--base-url", default=DEFAULT_BASE_URL)
    tokens.add_argument(
        "--regenerate", action="store_true", help="기존 토큰을 폐기하고 새로 만듭니다."
    )
    serve = commands.add_parser("serve", help="라벨링 API를 실행합니다.")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=5174)
    serve.add_argument("--audit", type=Path, help="기본값: <root>/label_audit.jsonl")
    args = parser.parse_args(argv)
    try:
        {"tokens": _tokens, "serve": _serve}[args.command](args)
    except (ValueError, FileNotFoundError, OSError, KeyError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
