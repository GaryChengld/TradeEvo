# C-S2 execution preparation

**Current status:** The owner-authorized `PKC-C-S2-001` run stopped on WinError 5 during PRIMARY artifact publication. Do not rerun or resume it. See the [failure diagnosis and recovery proposal](ntfs-publication-diagnosis.md). Any recovery needs separate owner authorization.

**Current platform:** Native Windows Standard Research Mode, owner accepted with weaker isolation. It does **not** provide OS-enforced filesystem isolation and is not equivalent to the preserved Linux backend. The Linux/bwrap receipt and command below remain historical preparation only. WSL installation is stopped. See [mode limits](native-windows-standard-mode.md).

**Run:** `PKC-C-S2-001` — **Configuration:** `strategies/iracs/config/package-c-s2.json` — **Active root:** `/home/gary/iracs-data` (native Linux ext4) — **Source root:** `/mnt/c/Workspaces/sharedData/ODTE-SPX/rawdata` — **Authorization status:** `OWNER_AUTHORIZATION_REQUIRED`

The canonical configuration SHA-256 is computed over the repository's canonical JSON representation. Generate the receipt template only after the final implementation commit exists:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/package_c_s2.py \
  --receipt-template "$(git rev-parse HEAD)" \
  > /home/gary/iracs-data/authorization/PKC-C-S2-001.template.json
```

The template is non-authorizing. Its canonical config SHA-256 is computed by the template function and binds the accepted IR003 pricing-model byte identity `932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce`. After separate owner approval, install the owner-authorized canonical receipt under `/home/gary/iracs-data/authorization/PKC-C-S2-001.json` with mode 0600, then use the hash supplied by the authorization:

```bash
export IRACS_OWNER_PKC_C_S2_SHA256='<owner-supplied-receipt-sha256>'
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=strategies/iracs/src/python \
python3 strategies/iracs/tools/package_c_s2.py \
  --authorization /home/gary/iracs-data/authorization/PKC-C-S2-001.json \
  --authorization-sha256 "$IRACS_OWNER_PKC_C_S2_SHA256"
```

Runner preflight requires a clean `strategy/iracs` checkout, exact pinned configuration/design/build/calendar/manifest/pricing identities, all 148 authorized source identities, reviewed Linux runtime, private ext4 storage, Java 25, and bwrap with network and PID namespaces. It does not scan directories for dates or fall back to unrestricted execution. Geometry output, a full inventory artifact and the final seal's complete pre-seal file listing are immutable. No execution occurred as part of this readiness work. The current WSL runtime lacks bwrap and Java, so actual CLI sandbox probes remain blocked and C-S2 is BLOCKED pending that verification.

The VIX band thresholds remain unspecified. Current summaries retain VIX available/missing-or-unsupported groups without binning; owner review must decide whether bins are required before execution authorization.

## Native Windows receipt and command (future owner authorization required)

The scientific file `config/package-c-s2.json` remains unchanged. The separate operational manifest is `config/package-c-s2-windows-runtime.json`; its SHA-256 is bound into the receipt and explicitly records `NO_OS_ENFORCED_FILESYSTEM_ISOLATION`. The owner accepted this mode for a minimum adaptation, but this instruction did not authorize historical pricing. Do not create an OWNER_AUTHORIZED receipt from this readiness record.

After the implementation is reviewed and committed, an owner may request a non-authorizing template:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
python strategies/iracs/tools/package_c_s2_windows.py `
  --receipt-template (git rev-parse HEAD) `
  > C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-windows.template.json
```

Only after separate historical execution authorization, install the exact canonical owner receipt under `C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-windows.json`, supply its independently provided hash, and run:

```powershell
$env:PYTHONPATH='strategies/iracs/src/python'
$env:JAVA_HOME='C:\Program Files\Java\jdk-25.0.4.1'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
python -m venv C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2
C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2\Scripts\python.exe `
  strategies/iracs/tools/package_c_s2_windows.py `
  --authorization C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-windows.json `
  --authorization-sha256 '<owner-supplied-sha256>'
```

The runner checks a clean `strategy/iracs` checkout, explicit receipt, pinned calendar/manifest/design/pricing identity, approved Windows roots, Java 25 and NTFS. Its Java worker receives only the strict T-only projection as an application-level boundary; Windows does not enforce that boundary against the current-user process. Execution remains unauthorized until a separate receipt and readiness review.
