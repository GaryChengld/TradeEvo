# IRACS lessons learned

Only lessons tied to evidence. `[Enn]` refers to the
[IR001 evidence register](research/IR001-data-readiness/evidence-register.md).

- **A lookback's anchor rule decides what exists at 10:00.** Requiring the anchor slot makes every 30-minute feature
  absent at 10:00; using only the bars inside the window makes it exist on the 71 complete-opening days. Fix the rule
  before defining features. (IR001, [E13], [E14])
- **A field name is not its meaning.** `v` and `vwap` on SPX candles carry SPY volume. (IR001, [E04])
- **A time label is not a receipt time.** One label covers several symbols and no arrival time is stored, so causal
  claims about VIX, ADD and TICK are assumptions. (IR001, [E05], [E06])
- **Two readers, two behaviours.** The Java engine and the Track B code differ in fill tolerance, lookback matching,
  opening handling and calendar. State which one a result used. (IR001, [E11], [E12], [E18])
- **An archived label set carries its own deadline and clocks.** MR028 matches the excursion definition but stops at
  15:00 and has no 12:00 decision. Check both before reuse. (IR001, [E24], [E26])
- **Underlying excursion is not option stop risk.** Earlier work found most modeled stops without a short-strike
  touch. (Track B MR025, [E32])
- **A shared feature name proves nothing.** None of the 18 features present in both Java and Python matched exactly.
  Compare formulas, anchors and missing-data rules. (IR002, [feature inventory](research/IR002-feature-inventory/feature-inventory.md))
- **One code base can hold two conventions.** Track B has anchored and bars-only lookbacks, and two basis-point
  denominators. Cite the function, not the project. (IR002, G03, G04)
- **Check identities before sizing a model.** 15-vs-15 acceleration equals `2 × displacement15m − displacement30m`.
  (IR002, dependency map)
- **Read the engine's own warnings before theorizing.** The 146/148 difference was answered by two lines in an
  existing run result, while two written records disagreed. (IR002, G12, G13)
- **The same number can name different quantities.** "1.10" was a net-credit target in E023 and PCV2; in IRACS it is
  the short option's premium. Check what a target is measured on before reusing positions. (IR003, H11)
- **A normalized risk label carries its pricing model.** ADR's denominator is a model-chosen strike, so the pricer
  identity belongs in the label's identity. (IR003, report J)
- **Check the algebra of a stress scenario against the stop rule.** Factors that cut credit and raise debit can
  trigger a 100% stop with no market move when credits are small. (IR003, H22)
- **A clamping function hides construction errors.** The spread pricer bounds values to [0, width]; validate the legs
  before relying on it. (IR003, construction contract)
- **A partial excursion is a bound, not a label.** A missing future bar can only raise the maximum, so keep it as a
  lower bound; treating it as exact, or silently dropping it, both distort risk. (IR004, label schema)
- **"Deadline" means whatever the study set.** The earlier deadline excursions stop before 15:00 and cannot serve a
  15:45 rule. Check the clock behind a name. (IR004, J03)
- **A day-file hash is not a point-in-time identity.** It covers the future and does not exist live; digest the
  observations actually used. (IR004, K2)
- **A neighbour count equal to the minimum pool is not nearest-neighbour estimation at first.** Check what share of
  history k selects before judging whether features add anything. (IR005, report A)
- **A quantile rank rule has its own expected coverage.** `ceil(p·n)` of n values sits at `r/(n+1)`, below p; for risk
  that is the wrong side. (IR005, quantile contract)
- **A fixed distance limit is not equally strict for models of different size.** Averaging more groups changes how many
  dates pass. (IR005, matching contract)
- **Do not decide a threshold from a derived float.** An exact equality can read as a breach after a chain of
  multiplications and divisions; compare exact products. (IR006, V01)
- **Check whether two risk conditions are the same condition.** A quantile limit is a minimum path count, so a high
  joint threshold can make it redundant. (IR006, gate architecture)
- **A rescaled evaluation is not a second test.** ADR coverage is underlying coverage on the clocks with a candidate.
  (IR006, validation requirements)

## IR006–IR008 review and architecture

- A support projection is itself future information at the current decision clock. Separate it from risk magnitudes and release it to historical matching only for eligible earlier sessions.
- Keep complete-only calibration separate from equal-date outcome-support and identification bounds. Underlying forecast validation and ADR coverage share the same forecast and are not independent evidence.
- Use an explicit exploratory allow-list, immutable phase receipts and role-scoped file access. A matching date range or configuration alone cannot establish cohort identity or prevent leakage.
- Record these as design constraints. No historical or implementation evidence was added by these drafts. [IR007](research/IR007-walk-forward-architecture/report.md), [IR008](research/IR008-research-isolation-reproducibility/report.md)

## Package A synthetic verification

- Identical causal prefixes produced the same L1, readiness and digest when future rows changed. Whole-source identity belongs to provisioning.
- A date with feature support can still lack a complete path. Keep supported-clock selection and feature-only scaling distinct, with exact cross-language eligibility and selected order.
- Scope isolation findings to the tested runtime and role. The WSL support worker denied synthetic file and subprocess reads while publishing the expected support record. Historical role provisioning remains subject to review.
- Compare each registered incremental model contrast even if all-model common support is insufficient. [Synthetic verification](research/IR008-A-support-foundation/test-report.md)

## Package A historical readiness review

- Bind the availability artifact to DECIDE before opening same-day support. Preserve separate identities for current causal inputs, historical release and after-close support. Verify committed DECIDE on restart.
- Binary64 basis-point order can change a threshold result even when formulas agree algebraically. The readiness regression restores IR005's divide-then-multiply order and covers the operational boundary.
- Published source digests document expectations. Matching the expected file at its approved path requires separate explicit access authorization. [Readiness review](research/IR008-A-support-foundation/readiness-report.md)

## IR009-S01 historical storage interruption

All 148 source files passed identity authentication. A same-volume atomic publication probe and integrity checks supported one safe restart, but a second denial at a later phase showed that the one-off probe was insufficient to establish reliable publication in the approved Windows-mounted environment. Keep receipt integrity and storage reliability distinct. Inspect both quarantines and preserve the immutable prefix before separately reviewing a bounded correction. The early prefix did not reach the registered minimum pools and cannot answer feasibility. [Run report](research/IR009-S01-estimator-support-census/report.md)

## IR009-S01 native resume

A matching source digest establishes file identity. Decoder compatibility requires a separate check. Native publication preserved the committed phases before the decoder found an absent VIX-history container. Review any treatment of the absent field separately, exercise it on synthetic data and preserve the exact approved bytes and missingness. [Native resume report](research/IR009-S01-estimator-support-census/report.md)

## IR009-S01 completion

Matching support is sensitive to the historical pool, model combination and period. Report all three alongside aggregate coverage. The completed census preserved source absence as missingness, including VIX-free reference eligibility, and kept realized joint support separate from estimation availability. [Completion review](research/IR009-S01-estimator-support-census/completion.md)

## IR009 protocol design

A feasibility census says nothing about precision. The accepted floors (30 dates, both late periods) leave about 25 October–November dates, so a preregistered protocol must define INCONCLUSIVE as not-success and must name one primary number per comparison before any outcome is opened. Zero support in the earliest period followed from the pool floor and the calendar (57 dates against a 60-date minimum), which the published first-supported dates confirm, so it is not evidence about market regimes. State which observation contract a census used before planning a sensitivity: this one covered only the primary contract, so DELAY5 support is unmeasured. [IR009 report](research/IR009-risk-prediction-validation-protocol/report.md)

## Package C research design

When the denominator of a normalized measure is known at decision time, the normalized score is the original score re-weighted, and quantile coverage is unchanged, so a normalized validation adds no independent confirmation of the forecast. Say so in the design, and put the new information (here, candidate geometry and pricer dependence) in the questions the study can actually answer. A probability calibration needs an event-rate floor, but the event rate is an outcome, so the floor is checked once at the single opening and reported, never tuned. [Package C design](research/PKC-package-c-research-design/validation-design.md)

## Package C implementation

Keep side-specific support denominators explicit: a valid clock on one spread side cannot compensate for a missing or invalid clock on the other. Support failures should remain local INCONCLUSIVE dispositions so they do not suppress unrelated comparisons. Geometry-only limits are bounds, not realized risk-breach frequencies. Synthetic cross-language fixtures should share the same premium/tie examples and preserve Java pricer outputs rather than porting the pricing model. [C-S1 amendment and implementation](research/PKC-package-c-research-design/amendment-001.md)

## Package C C-S1 correction and C-S2 readiness

For four PC1–PC4 families, the frozen one-sided Bonferroni tails are 1/80 and 79/80. Cross-language geometry parity should compare canonical decimal strings on one shared fixture, not merely numerically close outputs. A geometry census can publish absolute risk limits and VIX availability strata without converting them into realized breach rates or inventing unfrozen VIX bins. Keep historical execution behind a receipt bound to the exact implementation, configuration and source identities. [Amendment 002 and readiness record](research/PKC-C-S1-C-S2-readiness/README.md)

## Native Windows storage and isolation

Two publication denials on the WSL-mounted Windows volume occurred despite one passing same-volume probe; their cause was not established. A later native ext4 copy was hash-verified and preserved the original evidence. Do not generalize those WSL failures into a conclusion about native Win32/NTFS. The owner later accepted Standard Research Mode's weaker assurance for the limited C-S2 adaptation. Its NTFS and strict-schema checks support integrity but do not enforce process/filesystem isolation or equal the Linux backend. [Windows mode record](research/PKC-C-S1-C-S2-readiness/native-windows-standard-mode.md)

The first native Windows C-S2 attempt encountered WinError 5 during a same-parent directory rename after staged files were closed. The exact cause was not established: the target was absent, inspected ACLs showed expected owner/modify rights, no current handles remained, and 100 synthetic calls through the same publisher succeeded. Preserve verified completed outputs and diagnose publication separately; do not attribute the error to antivirus or silently rerun. The authorized Windows-only write-once marker publisher now avoids directory rename, validates canonical marker/payload hashes, preserves failed attempts, and reads legacy artifacts. Its synthetic tests do not explain the original error, establish sudden-power-loss durability, or authorize recovery. [Diagnosis and implementation](research/PKC-C-S1-C-S2-readiness/commit-marker-implementation.md)

For a failed multi-stage census, authenticate the original inventory before appending artifacts, pin that baseline in an immutable recovery checkpoint, compare reused partitions with the preserved calculation output, and publish only missing partitions. A restart must verify baseline files remain unchanged and additions stay within authorized recovery paths. DELAY5 remains explicitly receipt-gated because it reads raw source and invokes pricing. [Synthetic-only recovery runner](research/PKC-C-S1-C-S2-readiness/recovery-runner.md)

## C-S2 seal finalization

Legacy-only publication roots must be included in recursive publication inventories alongside marker-backed artifacts. A corrected inventory should explicitly supersede the previous identity without replacing it. A final seal's own marker and payload must be excluded consistently from both the filesystem snapshot and publication-state comparison during post-publication verification; synthetic tests should exercise the actual verifier and confirm that extra files and corrupted payloads still fail closed. Keep the original finalizer commit embedded in the seal distinct from any later read-only verification commit. [C-S2 seal verification](research/PKC-C-S1-C-S2-readiness/seal-finalization.md)

## IR011-S0 design

A statistical protocol should describe the resampling method at the level of what is drawn, from which index set and how pairing across sides and policies is kept, not only by name, and the owner receipt should bind the method identifier, stream identities and a protocol-to-code traceability hash. A scope amendment must say clause by clause whether inference changes. For sequential policies the date, not the clock or the side, is the inference unit, and an estimand must penalize abstention so a policy cannot improve by trading less. Outcomes already seen for the registered calendar make that calendar exploratory for any policy informed by them, so a confirmatory sample must be decided before design freeze.

## IR011-S1 protocol preparation

Comparison types (improvement versus filter objective) are prospectively assigned research objectives fixed before outcomes, not mathematical consequences of filtering: a sequential policy can change the entry clock, selected side and outcome, and conflict handling can make a stricter predicate enter earlier. An earlier statement that a stricter policy cannot increase SafeEntryYield was wrong and was corrected in IR011-S1 revision 1. Registered limit vectors can drive both admission gates (through exact integer path counts) and outcome labels, which avoids new parameters. A protocol hash must not depend on identities derived from it: stream identities belong in a generated registry bound by the receipt. Structural inspection and scientific scoring need different receipt classes so a preflight can never authorize scoring.

Also from IR011-S1 revision 1: keep every registered draw and mark an undefined statistic INCONCLUSIVE instead of excluding draws (fixed ranks stay valid); use exact rejection sampling for uniform indices; control PASS (intersection) and FAIL (union) decisions separately; take guard statuses only from the exact sealed source and never transfer one predictor's status to another; identify selected historical paths by date and clock, not date alone; an S3-informed floor or designation change is a formal amendment that does alter inferential rules.

## IR011-S2 synthetic implementation

Keep the ordered session calendar separate from the intraday decision-clock grid in both input records and policy loops. A synthetic end-to-end run caught the initial mix-up before any historical access. Preserve outcome-blind policy modules and seal every date-level decision before outcome lookup. For paired unknown handling, keep the observed (E,S,U,K) vector intact, then allocate each policy's unknowns asymmetrically according to the registered adverse/favourable role. Canonicalize nested diagnostic keys before writing JSON so a separate verifier can reproduce exact bytes. The independent resampler should exercise forced rejection attempts as well as ordinary digest parity. [S2 report](research/IR011-S2-sequential-decision-engine/README.md)

## IR011-S2 repair-001

A clause ID found in implementation and test categories is not evidence that the clause is implemented or independently verified. The revised matrix marks a requirement verified only after matching its exact clause to the named function and targeted test; all other clauses remain explicitly unverified. Preserve prior synthetic publications and attach a clear supersession record to corrected evidence. For byte-level decision seals, normalize nested object keys to their published JSON strings before hashing, then have a separate process recompute the seal and estimands from published records. Treat structural NOT_EVALUABLE as a reportable status, distinct from an ordinary no-trade date.

## IR011-S2 audit-001

A verifier that recomputes only what the result under test states (its own comparison labels, masks and decision rows) cannot detect a wrong verdict, identity or join; give every independent check a tamper ladder (altered verdict, altered identity, decision rows that disagree with the sealed records) before counting it as verification. A matrix generated from identifiers still needs checks that each named function and test exists and that the identifier is attributed to its defining row. Python's default 28-digit Decimal context rounds products and quotients, so an exact comparison needs Fraction or an explicit context. A structural status such as NOT_EVALUABLE must survive every aggregation, not only the comparison verdict, or it is reported as an ordinary no-trade. A configuration key that encodes an owner decision (the guard status) must be validated like the others. Differential tests written from the protocol text, with boundary values and ties, found no scientific defect where the S2 tests only compared the code with itself. [Audit report](research/IR011-S2-sequential-decision-engine/audit-001/README.md)

## IR011-S2 Repair 002-A

When a registered term is ambiguous, record the accepted owner reading before implementation and check it against the exact clause text. A distinction between a source capability and a missing individual record can be enforced by a declared record contract without changing the decision predicate. Diagnostic definitions should name their history source explicitly; recovery reporting from base admission history remains separate from the P4 admission condition. If a protocol explicitly fixes canonical bytes, test the exact byte sequence including its trailing LF before comparing derived identities. Side-restricted resampling must persist the source stream identity as well as the side result identity.

## IR011-S2 Repair 002-B

A verifier is only independent if it reads the registry from the frozen documents and recomputes identities, masks and ranks instead of trusting the result it checks; the corruption tests must then reseal edited records so that only the independent checks can catch them. Build exact values from integer units: the default 28-digit Decimal context rounds silently, and fixtures need steps below that precision to prove rounding would change a decision. A bounded fixture must be sized for the bootstrap it feeds, since small calendar shares make intervals UNDEFINED and hide the verdict branches; designed rows are the cheaper way to reach PASS, FAIL and each INCONCLUSIVE reason. Convert production objects with the same serializer the result uses before comparing them with an independent recomputation. In a traceability matrix, resolve every function and test reference mechanically and downgrade any row left without executable evidence, so the totals stay honest rather than rounding up to full coverage.

## IR011-S2 SM-16 verification

A flag computed from two verdicts needs a fixture where the verdicts really differ, and the cheapest way to find one is a screen with the independent verifier's integer code before any production run. Contiguous episodes of unsafe dates make block 10 wider than block 5, so a one-sided margin can pass at block 5 and fail at block 10. To run an unmodified end-to-end function at bounded cost, wrap the expensive callee for that process only, delegate the comparison under test to the real function and log what it returned, so the evidence still comes from production code. A verifier whose flag check runs only on full recomputation needs the flag derived separately when it is run on a subset.

## IR011-S2 closure

Close a stage only against its recorded totals and derive them from the earlier matrix plus named supplements, so each upgrade traces to evidence. Keep frozen-text inconsistencies and later-stage gaps listed as binding items in the closure record, so closing a stage does not quietly waive them for the next one.

## IR011-S3-A preparation

Check what a sealed record actually stores before relying on a protocol clause that says "stored record": the IR010 prediction rows hold neither J nor the per-horizon pass counts, and the normalized record schema was never implemented. A float-text quantile is not an exact value even when it looks decimal; the exact inputs sit in neighbouring fields. A file format that serves both as history and as outcome source cannot be split by field, so the access boundary has to be set at artifact and date level, and an owner decision is needed on what counts as protected.

## IR011-S3-B1 integration

A mutation check (change one comparison, rerun) showed the date-boundary test did not isolate the date rule, because the release index also blocked the read; a test must defeat the other guards to prove one. Bind identities such as the calendar hash in code, not only in the receipt.

## IR011 Amendment 001 and S3-B1 completion

When a proposed mapping would change which dates count as supported, check it against the protocol's own worked example before implementing it; here the registry's April to June example ruled out counting history-starved dates as available. Keep four availability facts separate (current inputs, valid estimate, geometry, gate success) and cross-check each reason code against the record it describes. Preserve the superseded revision in place and register an amendment beside it, so earlier evidence keeps verifying.

## IR011-S3-B2 structural inspection

Kernel confinement should be checked on the filesystem where the artifacts really live before the design is fixed: Landlock file grants failed closed on the NTFS mount, which forced a staging step. Read a protocol's own handling clause before reporting a guard status as a conflict: the register said REF cells stay UNRESOLVED only until the preflight reads them, so the real finding is that the read succeeded and needs owner confirmation, not that the register was wrong.

## IR011-S3-C historical census

Run the independent verifier on real-format data before the census, not after: its first real-data use failed on the digest form the census adapter already handled. Measure peak memory per stage on a stress fixture before the first real run; an aggregation that holds every daily result cost two aborted runs, while the streaming form stayed under 120 MB at every stage. Check the memory gate continuously, not only at start (Windows free memory dipped about 2.5 GB during the run). Keep telemetry scripts in files, not inline shell strings: a quoting defect silently emptied the WSL columns of an earlier sampler.


Numerical re-derivation and access control are different verification properties; a verifier that only recomputes numbers (or checks that dates are strictly earlier) proves neither file identity nor authorized access. Build the identity, lineage, projection and audit checks and run them confined from the start. Report completeness percentages from a generated matrix and never carry prior evidence over a clause whose text changed.

## IR011 S4 readiness completion

A traceability gap list built from literal id matching understates the work: matching a multi-line requirement as whitespace-normalized text located 17 of 20 "not located" units at once and exposed two changed clauses (VT-4, CP-2) that the single-line match had hidden. Let the generator verify that every cited function and test exists, and keep adequacy a human review: existence proof is not evidence of coverage. Write the independent reference from the registry text with the standard library only; a reference that imports the code under test is not independent. Count only what exists, keep deferrals out of both numerator and denominator, and state the one rule that still blocks (here an owner grant) next to any 100% so the figure cannot be read as authorization.

## IR011 S4 readiness completion

Register the authorization and commit-push it before the first access, and make the launcher prove that order itself (tracked, unmodified and reachable from the pushed branch): it turned a procedural promise into a checkable gate and survived the one re-registration that RUN-001 forced. Derive a structural inspector's expectations from the producer code (side order, key names), not from memory: the first real run failed only because the inspector assumed the wrong side order, and it also exposed the real incompatibility (`state` versus `status`) that no amount of reading the consumer alone would have shown. Keep outputs whitelisted by construction and assert it on the report, not just in review. WSL `/tmp` is cleared when the distribution restarts: copy a result into the repository in the same invocation that writes it.

## 2026-12-12 IR011-S4 Repair 001

A traceability matrix must count a test only when a recorded run shows it passing; reference counts can look complete while asserting nothing. Run a long suite one module per process and persist each record on completion, so a memory kill loses one module, not the run. A caller-supplied authority object is not an authority: only the code path that checked the receipt should be able to mint it. A verifier run in the same process can be skipped; run it in a separate pinned process and accept only an exact result hash with no omitted checks beyond the standing limitations. Mark pinned evidence files `-text` before their hashes are recorded, or Windows line-ending conversion changes the bytes. A dirty-tree flag on WSL over an NTFS checkout can be line endings only; confirm with `core.autocrlf=true` before reporting it. In shell heredocs and Python strings, avoid backticks in unquoted contexts: they execute.

## 2026-12-12 IR011-S4 Final Execution Controls

Run the first locked test pass from a clean clone on the intended filesystem, not from a synced working tree: the synced Windows tree hid that a sealed pin was the CRLF form of a file the repository stores as LF. Never edit implementation paths while a test record is being written; the dirty-tree flag and the later commit both invalidate it. Record tests after the last implementation commit, and keep superseded records out of the matrix instead of overwriting them. Strict exact-number parsing belongs on identity and scientific documents, not on test records with a timing field. A probe harness that returns strings (`DENIED:PermissionError`) must be counted by prefix. A hard link inside a create-only directory is within the granted right; test the link that matters (a staged file into the output) and let the parent's exact output-set check catch the rest. `wsl.exe` arguments with parentheses or redirections break through nested shells: put the commands in a script file. Kill background drivers by their own process ids, never by image name. Evidence bound to an implementation commit must be accepted by ancestry with unchanged implementation paths, not by equality with HEAD, or the first documents-only commit turns valid evidence INVALID; check the statuses from a fresh clone of the final commit before pushing.


**IR011-S4 closure (FC-A1 to FC-A5).** A validator that recounts its requirements from the document it validates admits a narrower document: pin the reviewed inventory in code and compare identities, not counts. Completion cannot be proved from inside the run directory; keep a ledger or a recorded digest outside it, or re-run the pinned verifier. A child that outlives a crashed parent must die with it (parent-death signal) and recovery must prove it gone before removing protected work. A fixture attribute named `run` shadows `unittest.TestCase.run` and fails far from its cause. A stand-in deployment tree with one account standing in for both root and the service cannot check that the service cannot write, so that single rule is skipped there and only demonstrated after real provisioning. A test-only fix after the records changes the implementation paths and invalidates every record: batch fixes first, record once. Git Bash rewrites `PYTHONPATH` entries such as `C:/x`; use relative `;` entries. A directory that is the shell's working directory cannot be deleted ("in use"). Changing system accounts needs the owner's explicit approval and `sudo`; prepare the scripts, default them to a dry run and say what was not demonstrated.

**IR011-S4 deployment provisioning.** A create-only evidence file must be created atomically (`noclobber`, `O_EXCL`), not by an existence check followed by `tee`; and a report piped through `tee` loses the failing step's exit status unless it is read from `PIPESTATUS`. A precondition that a protected directory is empty belongs before the step that measures it, and must fail the whole run, not only print. Privileged scripts are reviewed in full before execution, and an ordinary user can only prove their output handling, so say so. Edit a script that has already produced evidence only into a new file name, or record its digest first: the first owner run's script bytes were not preserved. The Bash tool expands backticks even inside a quoted heredoc: write text containing backticks with the Write tool, never inline.

**IR011-S4 RUN-006 staging.** An authorization is a record bound to the exact plan, source, destination, tool and operations with a named owner and a validity window, not the existence of a file; make the tool recompute every bound value and refuse a draft. When the owner runs a step before the review, review the preserved reports afterwards and say so. A failed bulk copy of protected data should remove what it created. Evidence bound by a tool digest breaks under line-ending conversion: keep such files LF and fail closed.

**IR011-S4 value provisioning.** A bound, mechanically checked authorization record plus a dry run that must report authorized=true and an apply that must be handed that exact report made the execution reviewable end to end: the review afterwards was a recomputation of digests, not trust. Record the owner-supplied identity as an assertion, and say that the protection boundary covers the staged copy, not the source. Reports that print a RESULT line only on success are weaker evidence than reports that print the numeric exit status: print both.

**IR011-S4 activation change 001.** Read the whole gate chain before writing the delta: two code-verified findings (the FIXED_ROOTS preflight could not save its result under the read-only deployed checkout, and a preflight taken before activation is invalid for the activated package while the old validator refused the activated flag) decided the order, and a rehearsal preflight on the old code would have been wasted. A new gate belongs beside the old one, not in place of it, and its tests must show both refuse every defect on their own, that every refusal precedes any value read or reservation (sentinels on each later step plus a positive control that stops at the first sentinel), and that mutating each control fails a named test. A record-taking script must set its import paths the way the earlier records were taken and must not collide with a still-running earlier attempt: stop stray processes before retaking, delete the unusable take, and say so in the results. The Bash tool refuses very long single commands and a shell script rewritten while it runs can silently change what runs: put commands in script files and do not edit a script that is executing.

**IR011-S4 activation closeout 001.** Hash-then-reread is the recurring defect: every evidence file must be read exactly once and the same bytes hashed, parsed and staged; a test that counts file reads and one that changes the file after authentication caught what review had to find by hand. Rehearse owner-side shell scripts as written, as a non-root user on an invented tree, with stubbed privileged commands: it found a real bug (the staging repository had no ref) that unit tests of the Python side could not, and failure-injection tests (a failing command that still exits 0, a busy lock, a changed transfer) are what make "never report success after a failed step" a checked property. A mutation pass over the new tests is only meaningful after a mandatory baseline PASS; the first harness produced false catches because its cleaned environment broke every test. When a documented requirement is described in two places (here S4 versus S5 preflight timing), re-read the amendment itself before repeating either description. Record-taking commands need the same module path as the development run: one record errored only because the repository root was missing from the path, and was kept aside as not evidence.

**IR011-S4 AC-A5 binding repair.** A handoff test that stubs the part of the system under test hides its defects: the earlier handoff test used one implementation value and mocked the matcher, so it could not show that the owner's record (naming F) and the receipt (naming A) disagree. Use real history with distinct commits for every commit identity the runbook creates, and drive the production predicate of each side (here the confined child's gate and the work order) rather than a copy of it. When two gates must agree, make both apply one equality, so a mismatch is refused before a run is reserved instead of after.
