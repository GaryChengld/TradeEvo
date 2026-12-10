# C-S2 execution preparation

**Platform note:** The Linux/bwrap receipt template and command below are retained as historical preparation evidence only. The owner has stopped WSL installation and does not require WSL. Do not run this Linux command for research execution. Native Windows runtime and storage design is [proposed here](native-windows-runtime-design.md); implementation, synthetic verification, and a new platform-bound receipt require separate review/authorization.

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
