# IR011-S4 final scoring authorization: decision brief and owner instructions

Status: **PREPARED, AWAITING THE OWNER'S DECISION. Scoring authorization is WITHHELD.** The only record in this folder is an unsigned DRAFT. It is not at the
registered path, it has not been committed there, and the launcher reads only the registered path
(`research/IR011-S4-readiness/scoring-authorization/owner-scoring-authorization.md`). Nothing here opens a value file, creates a receipt or starts a run.

## 1. State accepted

* Deployed checkout `f9c92e85450156d223bee4157b5e5745b3fe80b1` (F, documents-only preflight publication; parent `620609c`; implementation `cc8d40c`),
  refreshed by the owner (`execution-20261212/refresh-F-*.txt`: `IMPLEMENTATION PATHS CHANGED: no`, `SELFTEST PASS`, `REFRESHED ... and verified`).
* `bindings` run by the service account under the restricted entry (`bindings-1.txt`): `status OK`, run `S4-RUN-001`, 29 binding keys, evidence
  `traceability_matrix VALID`, `preflight VALID`, `g1_lineage VALID`, `owner_authorization ABSENT`.

## 2. Independent verification of the saved bindings report (`bindings-verification-output.txt`)

* Against the published preflight: the report and the preflight's own bindings differ in exactly two keys, both expected: `implementation_commit`
  (`620609c` in the preflight, F in the report because the launcher runs at F) and `preflight_sha256` (`ABSENT` while the preflight was being produced, its
  published digest `e8f42c50…b13f9` now).
* Re-derived from repository bytes at F: `config`, `verifier`, `reference_resampler`, `traceability_matrix` (r9 `568422ff…81aa`), `preflight` and
  `scoring_manifest` digests; every key that is a registered pin (calendar, protocol core, registration, stream registry, value inventory `298e98aa…`,
  census seal, G1 receipt, guard projection and the rest) equals the report; grants and `field_scope_sha256` equal the code's registered values.
* The Linux execution package identity at F is `a16f254d…56e3` (92 files), equal to the report and to the preflight. The environment and fixed-roots
  identities come from the measured deployment and equal the preflight's.
* The draft record validates with the launcher's own `validate_owner_authorization` against these real bindings, and three negative controls (a changed
  package binding, another run, a widened grant) are refused.

## 3. What you are deciding

You are deciding whether to authorize **one** execution of the frozen run `S4-RUN-001`. The single grant is `OUTCOME_VALUE_READ_FOR_THE_REGISTERED_S4_SCORING_RUN`.
Authorizing it lets the confined evaluator (Landlock and seccomp, read-only staged inputs, no network) open the 148 protected historical value files (staged and hash-verified byte for
byte, never parsed by the provisioning or by this preparation), and compute the registered S4 result under the registered protocol, thresholds, estimators and verdict rules, exactly once.
The registered field scope (`field_scope_sha256` `d75ed3fc…50eb`) fixes which fields may be used and released. It cannot be undone: once the values are read the
run is consumed whether it succeeds or fails, and any failure or incomplete run is a stop, to be preserved and reviewed, not repeated.
It does not authorize a bootstrap or census rerun, any other run, any other grant or any change to the protocol. If you do not approve, do nothing:
the deployment stays as it is.

## 4. The draft record

`owner-scoring-authorization-DRAFT-unsigned.md`, sha256 `7e55cb2e03ae73076a3168436c5d3b03b8e09efbf92855ec81203d0a79f22c5f`. It names F as the
implementation commit, run `S4-RUN-001`, `single_run: true`, the one grant, the field scope digest, and the other 27 bindings of section 2. It is
installed unchanged; if you want anything different, do not install it.

## 5. Owner instructions (WSL terminal as `gary`; `<G>` is the commit that carries this folder, named in the chat message)

Approval and publication (your decision is the commit in step 2; nothing before it creates an effective record):

```
G=<G>; F=f9c92e85450156d223bee4157b5e5745b3fe80b1
C=$HOME/iracs-owner-clone; IRR=strategies/iracs/research/IR011-S4-readiness
D=$C/$IRR/final-controls/closure-001/deployment; R=$HOME/s4-reports
DR=$C/$IRR/activation-001/closeout-001/scoring-decision-001/owner-scoring-authorization-DRAFT-unsigned.md
REC=$IRR/scoring-authorization/owner-scoring-authorization.md

# 1. review: the folder README, then the draft, byte for byte
git -C $C fetch -q origin strategy/iracs && rm -f $D/fixed-roots-preflight.json && git -C $C checkout -q --detach $G
git -C $C status --short; git -C $C rev-parse HEAD            # expect: nothing, then $G
sha256sum $DR                                                 # expect 7e55cb2e03ae73076a3168436c5d3b03b8e09efbf92855ec81203d0a79f22c5f
less $DR

# 2. YOUR APPROVAL: create the one approval commit A (it adds only the record; write your own approval sentence in -m if you wish)
mkdir -p $C/$(dirname $REC) && cp -n $DR $C/$REC && git -C $C add $REC
git -C $C diff --cached --name-only                           # expect exactly the one record path
git -C $C -c user.name="$(git -C /mnt/c/Workspaces/TradeEvo config user.name)" -c user.email="$(git -C /mnt/c/Workspaces/TradeEvo config user.email)" \
  commit -q -m "owner approval: I explicitly authorize the single frozen run S4-RUN-001, bound to implementation $F"
A=$(git -C $C rev-parse HEAD); echo "A=$A"                    # tell the agent this value; the agent verifies and publishes A
```

After the agent confirms A is verified and published:

```
A=<A as printed above>
# 3. refresh the deployed checkout to A (documents only: expect IMPLEMENTATION PATHS CHANGED: no)
sudo bash $D/owner-refresh-code-r2.sh $R/refresh-A-dryrun-1.txt $A $C
sudo APPLY=1 bash $D/owner-refresh-code-r2.sh $R/refresh-A-apply-1.txt $A $C
# 4. assemble the authorized receipt (it carries F, the commit your record names)
sudo bash $D/owner-launch-s4.sh $R/assemble-dryrun-1.txt assemble $A
sudo APPLY=1 bash $D/owner-launch-s4.sh $R/assemble-1.txt assemble $A
# 5. execute S4-RUN-001 (second deliberate confirmation)
sudo bash $D/owner-launch-s4.sh $R/launch-dryrun-1.txt launch $A
sudo APPLY=1 CONFIRM=S4-RUN-001 bash $D/owner-launch-s4.sh $R/launch-1.txt launch $A
```

Stop at any `ABORT`, `FAILED`, `STOP`, `QUARANTINED` or `ROLLED BACK`; preserve the report and do not rerun. Reading or verifying the result is a separate step
that the agent takes only when you ask for it.
