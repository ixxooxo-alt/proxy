"""Sanitizer helper: loads private/suffixes.json at runtime so real airport names never appear in code/results."""
import json
import pathlib
import re

W = pathlib.Path(__file__).resolve().parents[1]
SUFFIX_FILE = W / "private" / "suffixes.json"


def _load_terms():
    if not SUFFIX_FILE.exists():
        return {}
    d = json.loads(SUFFIX_FILE.read_text(encoding="utf-8"))
    out = {}
    if d.get("primary"):
        out[d["primary"]] = "主机场"
    if d.get("backup"):
        out[d["backup"]] = "备用机场"
    return out


def sanitize_text(text: str) -> str:
    s = str(text)
    for raw, repl in _load_terms().items():
        s = re.sub(re.escape(raw), repl, s, flags=re.I)
    return s


def sanitize_obj(obj):
    if isinstance(obj, str):
        return sanitize_text(obj)
    if isinstance(obj, list):
        return [sanitize_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {sanitize_text(k): sanitize_obj(v) for k, v in obj.items()}
    return obj


def assert_clean(path: pathlib.Path) -> None:
    txt = path.read_text(encoding="utf-8")
    terms = _load_terms()
    for raw in terms:
        if re.search(re.escape(raw), txt, flags=re.I):
            raise RuntimeError(f"PRIVACY LEAK in {path}: found forbidden airport token")
    for rx, label in [
        (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "raw_ipv4"),
        (r"/Users/[^\s\"'<>]+", "users_path"),
    ]:
        for m in re.findall(rx, txt):
            if label == "raw_ipv4" and m in ("127.0.0.1", "0.0.0.0", "1.1.1.1", "8.8.8.8", "9.9.9.9", "208.67.222.222", "114.114.114.114", "223.5.5.5", "119.29.29.29"):
                continue
            raise RuntimeError(f"PRIVACY LEAK in {path}: {label}={m}")
