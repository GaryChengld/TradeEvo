# IR008-A synthetic verification report

## Results

- WSL2 Ubuntu 22.04, Linux 6.6.87.2 x86-64, unprivileged UID 1000, Python 3.10. **17 passed, 0 failed, 0 skipped.** Calendar/DST, validation, VIX, digest, prefix invariance, feature windows, support, matching, publication, release and access cases. No broader repository regression suite was run. Scoped regression cases use only synthetic bars and approved date metadata.
- Windows Python 3.12 with Java 17 and 25.0.4.1 (the repository targets Java 25). **139 parity cases passed**: 101 matching, 9 horizon support, 28 raw prefix, feature availability and representation, and 1 reference digest-byte fixture. Exact operational state, date/clock selection and order, counts and input digests. Feature representations were compared by binary64 bits on the fixture set.
- Support worker kernel denials: raw decoy, risk-value decoy, current-session support decoy, unauthorized session decoy, protected decoy, symlink alias, unauthorized subprocess and socket creation. Authorized result bytes matched the in-process support output. Application checks also rejected traversal, role date/phase, mismatched digest, corrupt version, nested prohibited values and symlink or hardlink aliases. All files were invented. These tests establish the exercised boundary, not Windows-native isolation or authorization for any historical source.
- Two fresh Windows and WSL processes reproduced the L1 artifact, availability artifacts and DECIDE/OPEN/RELEASE receipts exactly. Summary SHA-256 `50d7af154280bfb233d32cf37a6443ebffac86e4bf2a796b44b97cb83dba3ebf`. L1 artifact `51efec9f92bac51234bd642cd9aa761e5e09870b9061d5adcf235b1da463ea75`. Uses the frozen specification LF SHA-256 `2a00788ffbd74265d31b66a63b3c0200234c47debbc52507aa6f204153c4ba29`. Calendar date-list SHA-256 `c9663ba89908304fee6288cc2c06011cbfe41a529431667e3677b5cd6c2dda3f`.

## Reproduction from repository root

WSL commands (under Ubuntu 22.04):

```sh
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python IRACS_ISOLATION_TEST=1 python3 -m unittest discover -s strategies/iracs/fixtures/synthetic -v
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python:strategies/iracs/fixtures/synthetic python3 strategies/iracs/tools/synthetic_reproduction.py
```

Windows PowerShell for Java and independent reproduction:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = 'strategies/iracs/src/python;strategies/iracs/fixtures/synthetic'
python strategies/iracs/tools/synthetic_java_parity.py
python strategies/iracs/tools/synthetic_reproduction.py
```

Test runs use unique synthetic temporary roots and remove their own files only. The receipts above retain deterministic identities and denial outcomes. A first isolation test failed because seccomp's shared library was loaded after file confinement, so its load now occurs before the filesystem restriction, with both restrictions in place before any role input. A first reproduction fixture removed a scheduled anchor only from its support side. The coordinator rejected it, and the fixture's missing bar was moved beyond the decision grid. Subsequent fresh Windows and WSL runs agreed.
