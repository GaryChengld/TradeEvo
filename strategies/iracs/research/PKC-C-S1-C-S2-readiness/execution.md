# C-S2 execution preparation

**Current status:** The owner-authorized `PKC-C-S2-001` run stopped on WinError 5 during PRIMARY artifact publication. A Windows-only write-once marker publisher and synthetic verification have been implemented. No recovery or continuation has run. The run remains blocked pending separate owner authorization and a recovery execution implementation/command. See the [failure diagnosis](ntfs-publication-diagnosis.md) and [bounded recovery procedure](commit-marker-implementation.md).

**Current platform:** Native Windows Standard Research Mode, owner accepted with weaker isolation. It does **not** provide OS-enforced filesystem isolation and is not equivalent to the preserved Linux backend. The Linux/bwrap receipt and command below remain historical preparation only. WSL installation is stopped. See [mode limits](native-windows-standard-mode.md).

**Run:** `PKC-C-S2-001` — **Frozen configuration:** `strategies/iracs/config/package-c-s2.json` — **Original attempted roots:** `C:\Workspaces\sharedData\IRACS` and `C:\Workspaces\sharedData\ODTE-SPX\rawdata` — **Original execution receipt:** preserved; the authorized attempt failed during PRIMARY publication. No supplemental recovery receipt is authorized or installed.

The canonical configuration SHA-256 is computed over the repository's canonical JSON representation. The old receipt and command below are historical; they are bound to the previous implementation and do not authorize recovery. After review of the marker implementation, generate only a non-authorizing supplemental recovery template:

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
  --recovery-receipt-template (git rev-parse HEAD) `
  > C:\Workspaces\sharedData\IRACS\authorization\PKC-C-S2-001-recovery.template.json
```

The template is `OWNER_AUTHORIZATION_REQUIRED`; it does not authorize source access or execution. Any future owner-approved recovery must first use a dedicated reviewed recovery procedure. It must validate and reuse the 35 published PRIMARY dates and verified 7,104-row Java output without repricing, then continue DELAY5 only under separate explicit authorization. The previous execution command is intentionally not an approved recovery command.

No historical runner command is provided here: the recovery receipt is preparatory only and this task did not authorize recovery execution. Native Windows Standard Research Mode still lacks OS-enforced filesystem isolation.

## Dedicated recovery runner (implemented; execution not authorized)

The receipt fields, template command and exact owner-run command are documented in `recovery-runner.md`. The runner authenticates the original receipt and baseline inventory, reuses the 35 published PRIMARY partitions, checks the pinned Java input/output, and publishes only missing PRIMARY dates without invoking PRIMARY Java. DELAY5 reads sources and prices only when the supplemental receipt explicitly authorizes it. No actual run artifact, source, price or outcome was opened while implementing the runner; C-S2 remains incomplete and unsealed.
