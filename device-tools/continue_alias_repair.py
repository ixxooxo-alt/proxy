"""Minimal Loon source-alias repair for an explicitly reviewed offline copy.

Use propose(bytes, observation, replacement) only in memory on an inactive copy.
No file or URL is opened here. The caller retains the original for rollback.
Evidence must describe both numbered lines, their current state and listed counts
in that same copy. This does not infer which provider owns a node from its name.
"""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit


class Refuse(ValueError):
    """Fixed text only. Do not include subscription data in diagnostics."""


def require(ok):
    if not ok:
        raise Refuse("Source change refused. Check both declarations and the independent observations.")


@dataclass(frozen=True)
class Seen:
    active_line: int
    listed: int
    disabled_line: int
    disabled_listed: int
    alias: str
    inactive_copy: bool


TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,39}")
ENTRY = re.compile(r"([ \t]*)([A-Za-z][A-Za-z0-9_-]{0,39})([ \t]*=[ \t]*)(.+)")
SECTION = re.compile(r"\[([^\[\]]+)\]")
RESERVED = {"reject","direct","reject-drop","proxy","auto","fallback","default","final","reject-200"}


def _state(rhs):
    # Reject unfamiliar or quoted comma syntax. URLs that contain '=' remain intact.
    fields = [s.strip(" \t") for s in rhs.split(",")]
    require(fields[0].startswith(("https://","http://")))
    require(not re.search(r'[\s"\\]',fields[0]))
    try:
        parts = urlsplit(fields[0])
        valid = bool(parts.hostname) and (parts.port is None or parts.port > 0)
    except ValueError:
        valid = False
    require(valid)
    opts = {}
    for field in fields[1:]:
        key,sep,value = field.partition("=")
        key = key.strip().lower()
        value = value.strip()
        require(sep and re.fullmatch(r"[a-z][a-z0-9_-]*",key))
        require(key not in opts and value and not re.search(r'[\r\n;#]', value))
        require(re.fullmatch(r'(?:"[^"]*"|[^\s"]+)',value))
        opts[key] = value.lower()
    require(opts.get("enabled") in ("true","false"))
    return opts["enabled"] == "true"


def propose(data, seen, replacement):
    """Return new bytes. Refuse unsupported/ambiguous cases, including a second application."""
    require(type(data) is bytes and 0 < len(data) <= 4000000 and type(seen) is Seen)
    require(seen.inactive_copy is True)
    require(all(type(i) is int for i in (
        seen.active_line,seen.listed,seen.disabled_line,seen.disabled_listed)))
    require(seen.listed>0 and seen.disabled_listed==0)
    require(0<seen.active_line<seen.disabled_line)
    for label in (seen.alias,replacement):
        require(type(label) is str and TOKEN.fullmatch(label) and label.casefold() not in RESERVED)
    require(seen.alias.casefold()!=replacement.casefold())
    try:
        text=data.decode("utf-8")
    except UnicodeError:
        text=None
    require(text and not re.search(r"[\0\v\f\x1c-\x1f\x85\u2028\u2029]|\r(?!\n)",text))
    lines=text.splitlines(keepends=True)
    section=""
    seen_sections=set()
    providers=[]
    references=0
    for index,raw in enumerate(lines,1):
        body=raw.rstrip("\r\n")
        if index==1:
            body=body.lstrip("\ufeff")
        stripped=body.strip(" \t")
        if not stripped or stripped.startswith(("#",";","//")):
            continue
        if stripped.startswith("["):
            match=SECTION.fullmatch(stripped)
            require(match)
            section=match[1].strip().casefold()
            require(section not in seen_sections)
            seen_sections.add(section)
            continue
        if section=="remote proxy":
            row=ENTRY.fullmatch(body)
            require(row and row[2]==seen.alias)
            providers.append((index,_state(row[4]),row.start(2),row.end(2)))
            continue
        # Even a stray reference to the proposed new name makes this case ambiguous.
        require(not re.search(r"(?<![\w-])"+re.escape(replacement)+r"(?![\w-])",body,re.I))
        if section in ("proxy","proxy group","remote filter","policy","proxy chain"):
            name,sep,rhs=stripped.partition("=")
            require(sep and name.strip() and name.strip().casefold()!=seen.alias.casefold())
            if section=="proxy group":
                references+=sum(x.strip()==seen.alias for x in rhs.split(",")[1:])
    require(len(providers)==2 and references>0)
    first,last=providers
    require(first[:2]==(seen.active_line,True) and last[:2]==(seen.disabled_line,False))
    rownum,_,a,b=last
    before=lines[rownum-1]
    require(before[a:b]==seen.alias)
    lines[rownum-1]=before[:a]+replacement+before[b:]
    candidate="".join(lines).encode("utf-8")
    require(len(candidate)==len(data)-len(seen.alias)+len(replacement))
    return candidate
