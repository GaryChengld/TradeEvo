# Data Exposure Registry — specification and initial register

**Status: APPROVED (user, 2026-12-07) as a management specification and an evidence-based initial register.** No software
module is developed for it. Entries are append-only; a status may only move toward more exposure, and no date is
reclassified. Nothing here opens, reads, parses or analyses any data: file names were listed from the directory, no
file after 2026-11-24 was opened.

## 1. Record fields (one row per date, per strategy version and access event)

| Field | Content |
|---|---|
| Date | trading date |
| Data Partition | `DEVELOPMENT` (2026-04-01..2026-08-31), `REFERENCE` (2026-09-01..2026-11-24), `POST-SEAL` (after 2026-11-24) |
| Access Status | what has been done with the date (see §2) |
| Strategy Version | version(s) that observed the date, or `none` |
| Freeze Status | `NOT_FROZEN`, or `FROZEN_AT <timestamp>` for the observing version |
| Outcome Access | who or what saw prices, signals, trades or P&L of the date |
| Eligible Validation Status | one of the six states in §2 |

## 2. States (distinct; none implies another)

| State | Meaning |
|---|---|
| **DEVELOPMENT_EXPOSED** | the date has been used for development, backtests or diagnoses; may keep being used for development, backtests and diagnostics; it is **not** independent validation data and must never be described as such |
| **SEALED / NOT_ACCESSED** | a date under the A021/A022 seal whose content has not been opened by anyone or anything that can change a strategy |
| **EXCLUDED / INELIGIBLE** | a date excluded by a recorded reason (kept as history) |
| **UNASSIGNED** | a date with no validation-window assignment; carries no validation eligibility |
| **REGISTERED_VALIDATION_WINDOW** | a date inside a formally registered validation window of a frozen candidate, with the candidate's freeze time recorded **before** the date was observed |
| **FORWARD_OBSERVATION_ONLY** | a date observed (for example by development paper trading or a developer's market watching) without proven isolation; may be reported, never counted as strict validation |

## 3. Rules

1. **Eligibility is not inherited from the seal.** `SEALED / NOT_ACCESSED` is a protection state, not a qualification:
   a date becomes `REGISTERED_VALIDATION_WINDOW` only through a registered validation batch of one frozen primary
   candidate (A021/A022, 250 valid days), with the freeze time recorded before observation.
2. **No blanket classification.** Dates after 2026-11-24 are not all declared validation-eligible. Their existing
   seal is kept; eligibility stays `UNASSIGNED` until a registration exists. Whether a date that already exists in
   the directory at the time of a future registration may enter a window (and how the "freeze before observation"
   requirement applies to it) is a decision of the formal protocol review, not made here.
3. Any access that shows prices, signals, trades or results of a date to a developer, a strategy, a Track B study, a
   dashboard or another session moves it to `DEVELOPMENT_EXPOSED` (or `FORWARD_OBSERVATION_ONLY` when
   no strategy change is derived from it); hiding P&L alone does not keep a date strictly sealed.
4. Existing exclusions and seal history are kept as written; entries are added, never changed or removed.
5. Nothing is read, parsed or analysed to maintain this registry. It records what is already documented.

## 4. Initial register (documented facts only)

### 4.1 Frozen research range 2026-04-01..2026-11-24
Raw files: **148** (bound overall hash `90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2`, re-verified
2026-12-07 within the file-name range). Valid trading days: **146** (list hash
`02bd591a7ac825f448851164d2a578c1589d64ff1ddf7738a8b5bdcbddf59c57`): development **95** (first valid day
2026-04-06, last 2026-08-31 or earlier), reference **51** (last 2026-11-24).

| Dates | State | Evidence |
|---|---|---|
| the 146 valid days | **DEVELOPMENT_EXPOSED** (development 95, reference 51) | used by A001 and every E-experiment up to E022 (research index) |
| 2026-04-01, 2026-04-02 | **EXCLUDED / INELIGIBLE** | files with duplicate or out-of-order candle/intraday times, skipped and reported by the engine (`README.md`, "Data errors"); not in the frozen valid-day list |
| 2026-11-02..2026-11-19 (subset of reference) | **DEVELOPMENT_EXPOSED**, additionally flagged *pricing-calibration days* | the option simulator's calibration used these days (research index, "Data periods") |
| 2026-06-30 | **DEVELOPMENT_EXPOSED**, flagged contamination level L3 | E022 contamination analysis (A034) |
| the other contamination-flagged days (L1 9 days, L2 7 days) | **DEVELOPMENT_EXPOSED**, flagged L1/L2 | E022 design; listed in the E022 records |

None of these dates is, or can be described as, independent validation data.

### 4.2 After 2026-11-24 (A021/A022 seal)
Files present in the raw-data directory by name (listing only, 2026-12-07): 2026-11-25, 2026-11-27, 2026-11-30,
2026-12-01, 2026-12-02, 2026-12-03, 2026-12-04 (**7 files**).

| Dates | State | Notes |
|---|---|---|
| those 7 dates | **SEALED / NOT_ACCESSED** with eligibility **UNASSIGNED** | no content opened by any E008/E022/M021 work; the integrity checks for this round listed names only and restricted every read to files up to 2026-11-24 |
| every later date | **SEALED / NOT_ACCESSED**, **UNASSIGNED** by default | no registration exists |

No date has been given `REGISTERED_VALIDATION_WINDOW`. No M023 batch is registered. Any later look at these dates by
a development process (including development paper trading) creates a new row and changes the status accordingly.

### 4.3 Dates seen indirectly
At 2026-12-07 no known process has displayed post-seal market paths, signals or economics. If the user or any session
has seen them outside TradeEVO records, that must be added as a new row; this registry cannot see it.

## 5. Open points (not decided here)
- Treatment of days that already exist at the time of a future window registration (§3 rule 2).
- The audited accessor and access log needed for strict SFV (framework §9) are not built.
- Paper trading is deferred; nothing in this registry depends on it.

BACKUP NOT AVAILABLE: this register and the data it describes exist on drive C: only.
