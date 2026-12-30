"""Guard (ticket 4203, re-report 2026-12-30): portal_server.py must hold NO credential-shaped string literal.

Complements tests/test_no_hardcoded_secrets.py (which judges by variable NAME). This one judges by the
SHAPE of the value, so a secret under an innocent name is still caught:
  - a 16-letter lowercase token or four groups of four lowercase letters (a Gmail / Google app password),
  - a vendor key prefix (sk-, ghp_, github_pat_, AKIA, xoxb-, AIza, PEM private key header),
  - any string literal passed as the second argument of a .login(...) call.
It never prints a value: only file, line and the rule that fired.
Run: python3 tests/test_no_credential_shaped_literals.py  (or pytest)."""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "portal_server.py")

SHAPES = {
    "app-password-16-lowercase": re.compile(r"[a-z]{16}"),
    "app-password-4x4": re.compile(r"[a-z]{4}( [a-z]{4}){3}"),
    "vendor-key-prefix": re.compile(
        r"(sk-[A-Za-z0-9_\-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}"
        r"|xox[baprs]-[A-Za-z0-9-]{20,}|AIza[0-9A-Za-z_\-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"),
}


def scan(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    hits = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            for rule, rx in SHAPES.items():
                if rx.fullmatch(n.value) or (rule == "vendor-key-prefix" and rx.search(n.value)):
                    hits.append((n.lineno, rule))
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "login"
                and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)):
            hits.append((n.lineno, "literal-passed-to-login"))
    return sorted(set(hits))


def test_portal_server_has_no_credential_shaped_literal():
    hits = scan(TARGET)
    assert not hits, "CREDENTIAL-SHAPED LITERAL in portal_server.py: " + ", ".join(f"line {l} ({r})" for l, r in hits)


def test_guard_detects_a_planted_literal(tmp_path=None):
    import tempfile
    d = tempfile.mkdtemp()
    f = os.path.join(d, "x.py")
    open(f, "w").write('def f():\n    smtp_pass = "' + "abcd" * 4 + '"\n    s.login(u, "whatever")\n')
    rules = {r for _, r in scan(f)}
    os.remove(f)
    os.rmdir(d)
    assert {"app-password-16-lowercase", "literal-passed-to-login"} <= rules


if __name__ == "__main__":
    test_portal_server_has_no_credential_shaped_literal()
    test_guard_detects_a_planted_literal()
    print("OK")
