# C-S2 native Windows Standard Research Mode

**Implementation/readiness update — synthetic-only; historical execution remains NOT AUTHORIZED.**

The owner selected native Windows Standard Research Mode for the minimum C-S2 adaptation. It uses the native Python 3.12 virtual environment, existing Java 25 and Maven wrapper, and local NTFS root `C:\Workspaces\sharedData\IRACS`. This choice explicitly accepts weaker isolation.

Standard Research Mode does **not** provide OS-enforced filesystem isolation for the Java child process. The process runs with the current user's Windows access. The sanitized T-only SPX/VIX projection, exact JSON schemas, owner receipt, and strict integrity checks limit accidental data flow and detect contract violations; they are not a security boundary against a compromised or adversarial child. This mode is not equivalent to the retained Linux Landlock/seccomp/bwrap backend.

The Linux backend and frozen scientific configuration remain unchanged. The separate operational runtime manifest binds the Windows mode and paths without changing the scientific configuration identity. The owner receipt template binds the implementation commit, frozen design/configuration, calendar, source manifest, pricing model identity, runtime manifest, roots, and the no-OS-isolation assurance. A historical receipt has not been provisioned.

The Windows adapter checks the approved local NTFS root, available capacity, reparse points, stable file hashes and immutable inventory; it reuses the shared write-once content-addressed publisher. New execution attempts use separate quarantine directories and preserve earlier partial attempts. These checks support integrity and recovery after ordinary process failures. Sudden-power-loss durability is not claimed.

Synthetic checks may use invented decision-time inputs and a temporary directory below the approved NTFS root. The real Java CLI may be run directly for these checks. Probes must not attempt to prove denied filesystem access: Standard Mode has no such denial guarantee. Historical source reads/pricing remain behind a later, exact owner authorization and are outside this readiness task.

Deferred by owner choice: AppContainer/Job Object, Windows Sandbox, native launcher, and sudden-power-loss durability guarantees. The prior Linux design proposal remains preserved for reference, not as a required Windows implementation plan.
