"""Ticket 4203: _send_reset_email must read its SMTP password from the environment and
fail closed (send nothing) when it is absent. Extracts the function with ast so the test does
not need the web framework installed."""
import ast
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_fn(smtp_stub):
    src = open(os.path.join(ROOT, "portal_server.py"), encoding="utf-8").read()
    node = next(n for n in ast.parse(src).body
                if isinstance(n, ast.FunctionDef) and n.name == "_send_reset_email")
    mod = ast.Module(body=[node], type_ignores=[])
    ns = {"os": os}
    sys.modules["smtplib"] = smtp_stub
    exec(compile(mod, "portal_server.py", "exec"), ns)
    return ns["_send_reset_email"]


class _Smtp:
    calls = []

    def __init__(self, *a, **k):
        _Smtp.calls.append("connect")

    def starttls(self):
        pass

    def login(self, user, pw):
        _Smtp.calls.append(("login", bool(pw)))

    def sendmail(self, *a):
        _Smtp.calls.append("send")

    def quit(self):
        pass


def _stub():
    m = types.ModuleType("smtplib")
    m.SMTP = _Smtp
    _Smtp.calls = []
    return m


def test_fails_closed_without_env():
    old = os.environ.pop("PORTAL_SMTP_PASS", None)
    try:
        fn = _load_fn(_stub())
        assert fn("a@example.com", "https://example.com/reset") is False
        assert _Smtp.calls == [], "must not even connect without a configured password"
    finally:
        if old is not None:
            os.environ["PORTAL_SMTP_PASS"] = old


def test_unset_logs_a_clear_line_naming_the_setting(capsys=None):
    import io
    import contextlib
    old = os.environ.pop("PORTAL_SMTP_PASS", None)
    buf = io.StringIO()
    try:
        fn = _load_fn(_stub())
        with contextlib.redirect_stdout(buf):
            fn("a@example.com", "https://example.com/reset")
    finally:
        if old is not None:
            os.environ["PORTAL_SMTP_PASS"] = old
    assert "PORTAL_SMTP_PASS" in buf.getvalue() and "NOT sent" in buf.getvalue()


def test_uses_env_when_present():
    os.environ["PORTAL_SMTP_PASS"] = "unit-test-placeholder"
    try:
        fn = _load_fn(_stub())
        assert fn("a@example.com", "https://example.com/reset") is True
        assert ("login", True) in _Smtp.calls
    finally:
        os.environ.pop("PORTAL_SMTP_PASS", None)


if __name__ == "__main__":
    test_fails_closed_without_env()
    test_unset_logs_a_clear_line_naming_the_setting()
    test_uses_env_when_present()
    print("OK")
