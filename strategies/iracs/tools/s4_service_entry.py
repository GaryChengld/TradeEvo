"""IR011-S4 restricted service-account entry. The ONLY intended noninteractive invocation of receipt assembly and the production launch.

    python3 -I -B /srv/iracs-s4/code/strategies/iracs/tools/s4_service_entry.py bindings S4-RUN-001
    python3 -I -B /srv/iracs-s4/code/strategies/iracs/tools/s4_service_entry.py assemble S4-RUN-001
    python3 -I -B /srv/iracs-s4/code/strategies/iracs/tools/s4_service_entry.py launch   S4-RUN-001

Started by the owner's root script (owner-launch-s4.sh) as the service account with ``env -i``, no terminal and no other argument. It accepts no
root, path, code or receipt from its caller (see ``iracs.s4_authorize.check_entry``). Output is a small outcome-free JSON report. Scientific
scoring needs the owner's separate written decision first; without the owner record ``assemble`` refuses and ``launch`` has no receipt.
"""
import json
import os
import sys
from pathlib import Path

IR = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(IR / "src/python")]


def main(argv: list[str]) -> int:
    from iracs import s4_authorize, s4_launcher
    from iracs.s4_launcher import production_spec
    try:
        spec = production_spec()
        report = s4_authorize.run_entry(argv, dict(os.environ), spec=spec, euid=os.geteuid(), egid=os.getegid(),
                                        stdin_is_tty=os.isatty(0), entry_file=Path(__file__).absolute(), isolated=bool(sys.flags.isolated))
    except (s4_authorize.AuthorizeError, s4_launcher.LaunchError, s4_launcher.ReceiptError, s4_launcher.IntegrityFailure) as exc:
        print(json.dumps({"status": "REFUSED", "stage": getattr(exc, "stage", type(exc).__name__), "reason": str(exc)[:400]}, sort_keys=True))
        return 3
    print(json.dumps({"status": "OK", **report}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
