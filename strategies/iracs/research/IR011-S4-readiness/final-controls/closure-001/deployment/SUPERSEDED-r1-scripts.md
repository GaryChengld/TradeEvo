# Superseded r1 owner scripts (withdrawn; do not run)

`owner-refresh-code.sh` and `owner-run-fixed-roots-preflight.sh` (activation change 001, commits `0850b1a` and `1d92594`) were found not fail-closed by the
independent audit of 1f0a240 (AC-A3, AC-A4): unchecked command statuses, an untrusted checkout source, an inherited environment, no shared lock, and a root
read of a service-writable report path. They are kept unchanged only as history. Their replacements are `owner-refresh-code-r2.sh`,
`owner-run-fixed-roots-preflight-r2.sh` and `owner-launch-s4.sh`, run according to
`../../../activation-001/closeout-001/owner-runbook.md`.
