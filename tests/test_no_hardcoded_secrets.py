"""CI guard (ticket 4203): fail if a password-like literal is committed.

Background: portal_server.py once carried a hardcoded SMTP password (smtp_pass)
in source. Secrets belong in the environment (fail closed), never in source.

This test is stdlib-only and runs under pytest or as a plain script:
    python3 tests/test_no_hardcoded_secrets.py
It scans git-tracked source files (or a directory walk when git is absent) and
fails if a secret-named variable is assigned a non-placeholder string literal.
It never prints the offending value, only file:line and the variable name.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCAN_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".bash",
            ".yml", ".yaml", ".toml", ".ini", ".cfg", ".env", ".conf")
SKIP_DIRS = {".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv"}
# This guard file itself names the patterns; it holds no secret.
SELF = os.path.abspath(__file__)

# name = "literal"  /  name: "literal"  /  "name": "literal"
SECRET_ASSIGN = re.compile(
    r"""(?ix)
    (?P<name>(?:[A-Za-z_][A-Za-z0-9_\-]*)?(?:pass(?:word|wd)?|secret|api[_\-]?key|private[_\-]?key|auth[_\-]?token|access[_\-]?token)[A-Za-z0-9_\-]*)
    ["']?\s*[:=]\s*
    (?:[rRbBfFuU]{0,2})(?P<q>["'])(?P<val>[^"'\s]{8,})(?P=q)
    """
)
# SMTP / mail credentials: no allowlist at all, any non-empty literal fails.
STRICT_NAME = re.compile(r"(?i)(smtp|mail|imap|gmail).*(pass|secret)|(pass|secret).*(smtp|mail|imap|gmail)")

PLACEHOLDER_WORDS = ("changeme", "change-me", "example", "placeholder", "your-", "your_",
                     "xxxx", "dummy", "redacted", "<", "todo", "not-set", "notset", "unset")


TEST_DIRS = {"tests", "test", "__tests__", "selftest-fixtures-fake"}


def _is_test_file(rel: str) -> bool:
    parts = rel.split(os.sep)
    base = parts[-1]
    return bool(set(parts[:-1]) & TEST_DIRS) or base.startswith("test_") or ".test." in base or ".spec." in base


def _is_placeholder(val: str) -> bool:
    low = val.lower()
    if low.startswith(("$", "{", "%", "http://", "https://", "/", "./", "../", "#", "@")):
        return True
    if "environ" in low or "getenv" in low or "process.env" in low:
        return True
    if any(w in low for w in PLACEHOLDER_WORDS):
        return True
    # identifier-like keys such as "access_token", "api-key", "auth.token" are names, not secrets
    if re.fullmatch(r"[A-Za-z]+([_\-.:][A-Za-z]+)+", val):
        return True
    if len(set(val)) <= 2:
        return True
    return False


def _baseline():
    """Optional tests/secret_literal_baseline.txt: lines 'relpath::varname' for PRE-EXISTING
    non-smtp findings still awaiting rotation. New literals still fail. smtp/mail names can
    never be baselined."""
    p = os.path.join(ROOT, "tests", "secret_literal_baseline.txt")
    try:
        return {l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")}
    except OSError:
        return set()


def _files():
    try:
        out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, check=True).stdout
        names = [n for n in out.decode("utf-8", "replace").split("\0") if n]
        paths = [os.path.join(ROOT, n) for n in names]
    except Exception:
        paths = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            paths += [os.path.join(base, f) for f in files]
    for p in paths:
        parts = set(os.path.relpath(p, ROOT).split(os.sep))
        if parts & SKIP_DIRS or os.path.abspath(p) == SELF:
            continue
        if p.endswith(SCAN_EXT) or os.path.basename(p).startswith(".env"):
            if os.path.isfile(p):
                yield p


def find_hardcoded_secrets():
    findings = []
    base = _baseline()
    for path in _files():
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for n, line in enumerate(fh, 1):
                    if len(line) > 4000:
                        continue
                    for m in SECRET_ASSIGN.finditer(line):
                        name, val = m.group("name"), m.group("val")
                        rel = os.path.relpath(path, ROOT)
                        if STRICT_NAME.search(name):
                            findings.append((rel, n, name))  # smtp/mail creds: never allowed, not even in tests
                        elif not _is_placeholder(val) and not _is_test_file(rel):
                            if f"{rel}::{name}" not in base:
                                findings.append((rel, n, name))
        except OSError:
            continue
    return findings


def test_no_hardcoded_secret_literals():
    findings = find_hardcoded_secrets()
    assert not findings, (
        "password-like literal(s) found in source (values withheld). Read secrets from the "
        "environment and fail closed instead: "
        + "; ".join(f"{p}:{n} ({name})" for p, n, name in findings)
    )


if __name__ == "__main__":
    f = find_hardcoded_secrets()
    for p, n, name in f:
        print(f"HARDCODED-SECRET {p}:{n} ({name})")
    print("OK" if not f else f"FAIL: {len(f)} finding(s)")
    sys.exit(1 if f else 0)
