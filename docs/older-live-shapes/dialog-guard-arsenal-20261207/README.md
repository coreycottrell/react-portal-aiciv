# Dialog guard for older live shapes of api_chat_send (ticket 4981, arsenal-art)

The repo's `portal_server.py` carries the dialog guard (commit d97eac5 on this branch). Arsenal's LIVE portal_server.py is an
older shape of `api_chat_send`, so the guard cannot be applied there by merging. These two patches are the same fix, made
against that older shape, kept here so they are not lost:

| File | Use when the live file is |
|---|---|
| `dialog-guard-arsenal.diff` | Arsenal's file as of 2026-12-07 (2444 lines, sha256 79801fb4...), WITHOUT the t4934 long-message kit. Result: 2490 lines, sha256 1f93fefd... |
| `dialog-guard-after-oversize-kit-t4934.diff` | the same file AFTER `apply_oversize_fix_t4934.py` (the kit runs FIRST). Result: 2593 lines, sha256 8a367504... |

If the live file is anything else, do not apply either blindly: apply the edits by hand, keeping every local change.

What the fix does: reads the screen (tmux capture-pane) before typing and before every Enter; with a Claude Code permission
dialog open it types nothing, presses nothing, answers HTTP 409 `delivered=false reason=dialog_open` and tells the owner in the
chat. Unreadable screen = old behaviour.

Test: `tests/test_chat_send_dialog_guard_arsenal.py` (6 by-effect checks on a private tmux server; the same file was used to
verify both diffs on a copy of Arsenal's file). Run: `python3 -m pytest tests/test_chat_send_dialog_guard_arsenal.py -q`.

These are applied by the AI that owns the container, on its owner's yes (self-deploy). Never pushed into a live AI from here.
Delivered package: ticket 4981. Checksums in `SHA256SUMS`.
