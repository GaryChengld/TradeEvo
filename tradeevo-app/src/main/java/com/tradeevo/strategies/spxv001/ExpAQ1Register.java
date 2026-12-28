package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Comparison register revision 005: every field or record that a comparison may treat differently from exact,
 * ordered equality. A path is exact, with [] for every element of the named array; there is no wildcard.
 * Acceptance is not part of the register: it is given by an authorization record that quotes the digest.
 */
final class ExpAQ1Register {
    /** C is the control replay, B a treatment against its original record, D a repeat against its first run. */
    enum Comparison { C, B, D }
    /**
     * COUNT is excluded across sides and reconciled with each side's journal; ROW_ORDINAL compares as the aligned
     * journal record; ENTRY_BLOCK fields belong to the reference's entry-selection block; UNORDERED compares exact
     * members without order; IDENTIFIER maps one run identifier; ORDINAL compares as the aligned record;
     * OMIT_RECORD leaves one validated record out of the pairing.
     */
    enum Method { COUNT, ROW_ORDINAL, ENTRY_BLOCK, UNORDERED, IDENTIFIER, ORDINAL, OMIT_RECORD }
    enum Status { ACTIVE, WITHDRAWN }
    enum Basis { PARENT_EXPLICIT, PARENT_CATEGORY, C1_EXPLICIT }
    enum Role { RUN, SESSION_RUN, SOURCE }

    record Rule(String id, Set<Comparison> comparisons, String path, Method method, Status status, Basis basis,
                String reason, String authority, String behaviorRelevance, String validation, String test) {}

    static final String VALUATION = "journal:V002Session$ValuationAssessment",
            EXPERIMENT_IDENTITY = "journal:V002Session$ExperimentIdentity";
    /** The two journal copies of a decision's entry block, and the object that holds each. */
    static final List<String> JOURNAL_BLOCKS = List.of("journal:V002Session$DecisionSnapshot.input.entry",
            "journal:V002Session$DecisionIdentity.input.snapshot.entry");
    static final String ROW_BLOCK = "decision.entry";

    private static final Set<Comparison> ALL = Set.of(Comparison.C, Comparison.B, Comparison.D);
    private static final Set<Comparison> C = Set.of(Comparison.C);
    private static final Set<Comparison> C_B = Set.of(Comparison.C, Comparison.B);
    private static final Set<Comparison> C_D = Set.of(Comparison.C, Comparison.D);

    static final Map<String, Role> IDENTIFIERS = identifiers();

    private static Map<String, Role> identifiers() {
        var out = new LinkedHashMap<String, Role>();
        for (var path : List.of("session.runId", "session.result.binding.runId", "decision.runId", "binding.runId",
                "result.binding.runId", "journal:HistoricalRun$Binding.input.runId")) out.put(path, Role.RUN);
        for (var path : List.of("session.result.sessionRun.id", "result.sessionRun.id",
                "journal:V002Session$RunIdentity.input.id")) out.put(path, Role.SESSION_RUN);
        for (var path : List.of("session.result.binding.identity.implementation", "binding.identity.implementation",
                "result.binding.identity.implementation", "journal:HistoricalRun$Binding.input.identity.implementation",
                "journal:V002Journal$Identity.input.implementation")) out.put(path, Role.SOURCE);
        return java.util.Collections.unmodifiableMap(out);
    }

    /**
     * Every journal field that holds a journal position; any other number is compared as it is. Source row
     * indices (ArchiveSource.ordinal, archiveRowOrdinal) are input identity, not positions, and are not listed.
     */
    private static final List<String> ORDINAL_PATHS = List.of(
            "SourceEnvelope$Projection.input.captureOrdinal",
            "V002Session$AccountingChange.input.lifecycleOrdinal",
            "V002Session$AdvanceEvidence.input.attemptOrdinal",
            "V002Session$AdvanceEvidence.input.lastJournalOrdinal",
            "V002Session$ExitStart.input.lifecycleOrdinal",
            "V002Session$FeeAssociation.input.accountingOrdinal",
            "V002Session$FeeAssociation.input.firstRecordedFill.accountingOrdinal",
            "V002Session$LifecycleIdentity.input.journalOrdinal",
            "V002Session$LifecycleIdentity.input.timerOrdinals[]",
            "V002Session$PostExitPath.input.start.lifecycleOrdinal",
            "V002Session$ProjectionBoundary.input.attemptOrdinal",
            "V002Session$ReconciliationRecord.input.journalOrdinal",
            "V002Session$ReconciliationRecord.input.previousOrderSubmissionBoundary",
            "V002Session$ReconciliationRecord.input.timerOrdinals[]",
            "V002Session$RecordedOrderEvent.input.lifecycleOrdinal",
            "V002Session$RecordedOrderEvent.input.submissionCause.lifecycleOrdinal",
            "V002Session$RecordedOrderEvent.input.submissionCause.submissionBoundaryOrdinal",
            "V002Session$SessionQuality.input.rawDispositions[].journalOrdinal",
            "V002Session$TerminalAccounting.input.ledger.lifecycleOrdinal",
            "V002Session$TerminalFeeEvidence.input.terminalOrdinal",
            "V002Session$WindowAttempt.input.ordinal");

    /** The same paths as journal paths: a position they hold must name a record in every comparison. */
    static final Set<String> ORDINALS = ORDINAL_PATHS.stream().map(p -> "journal:" + p)
            .collect(java.util.stream.Collectors.toUnmodifiableSet());

    /** The record names its own position. */
    static final String SELF = "SELF";

    /**
     * The kind of record each position points at, as its writer sets it; an empty set is a record of any kind.
     */
    static final Map<String, Set<String>> ORDINAL_TARGETS = targets();

    private static Map<String, Set<String>> targets() {
        var out = new LinkedHashMap<String, Set<String>>();
        for (var path : ORDINAL_PATHS) {
            String field = path.substring(path.indexOf(".input.") + 7);
            Set<String> to = switch (field) {
                case "captureOrdinal" -> Set.of("SourceEnvelope$Captured");
                case "lifecycleOrdinal", "start.lifecycleOrdinal", "submissionCause.lifecycleOrdinal",
                        "ledger.lifecycleOrdinal" -> Set.of("V002Session$LifecycleIdentity");
                case "attemptOrdinal" -> Set.of("V002Session$WindowAttempt");
                case "accountingOrdinal" -> Set.of("V002Session$AccountingChange");
                case "firstRecordedFill.accountingOrdinal" -> Set.of("V002Session$AccountingChange",
                        "V002Session$ReconciliationRecord");
                case "journalOrdinal", "ordinal" -> Set.of(SELF);
                case "timerOrdinals[]" -> Set.of("V002Session$Timer");
                case "previousOrderSubmissionBoundary", "submissionCause.submissionBoundaryOrdinal" ->
                        Set.of("V002Session$ReconciliationRecord");
                case "terminalOrdinal" -> Set.of("V002Session$TerminalAccounting");
                case "lastJournalOrdinal", "rawDispositions[].journalOrdinal" -> Set.of();
                default -> throw new IllegalStateException("No target kind for " + path);
            };
            out.put("journal:" + path, to);
        }
        return java.util.Collections.unmodifiableMap(out);
    }

    /**
     * Further positions the writers set, which the frozen register does not align. Each must name a record of this
     * kind in its own journal; a difference in its number is compared as before.
     */
    static final Map<String, Set<String>> REFERENCE_CHECKS = referenceChecks();

    private static Map<String, Set<String>> referenceChecks() {
        var out = new LinkedHashMap<String, Set<String>>();
        String session = "journal:V002Session$", attempt = "V002Session$WindowAttempt";
        out.put(session + "ForwardBoundary.input.attemptOrdinal", Set.of(attempt));
        out.put(session + "TerminalSupersession.input.journalOrdinal", Set.of(SELF));
        out.put(session + "TerminalSupersession.input.supersededTerminalOrdinal",
                Set.of("V002Session$TerminalAccounting"));
        // A rejected window names the first failure record of that window.
        out.put("journal:V002Journal$EnvelopeFailure.input.attemptOrdinal", Set.of("V002Journal$EnvelopeFailure"));
        out.put(session + "ArchiveConcordance.input.archiveOrdinals[]",
                Set.of("HistoricalObservations$ArchiveObservation"));
        out.put(session + "AdvanceEvidence.input.attempt.ordinal", Set.of(attempt));
        out.put(session + "AdvanceEvidence.input.attempt.earlierIncompleteAttempt", Set.of(attempt));
        out.put(session + "WindowAttempt.input.earlierIncompleteAttempt", Set.of(attempt));
        return java.util.Collections.unmodifiableMap(out);
    }

    /** C1 section 4.2, J-SET-01 to J-SET-10, comparisons C and D. */
    private static final List<String> LISTING_STRIKE_PATHS = List.of(
            "ControlledRun$Input.input.original.strikes[]",
            "ControlledRun$Input.input.projected.strikes[]",
            "SourceEnvelope$Captured.input.original.strikes[]",
            "SourceEnvelope$Projection.input.projected.history.listings[].strikes[]",
            "SourceEnvelope$Projection.input.projected.original.strikes[]",
            "SourceEnvelope$Projection.input.projected.projected.strikes[]",
            "V002Journal$ReceiptAudit.input.receipt.original.strikes[]",
            "V002Journal$ReceiptAudit.input.receipt.projected.strikes[]",
            "V002Session$WindowAttempt.input.receipts[].original.strikes[]",
            "V002Session$WindowAttempt.input.receipts[].projected.strikes[]");
    /** C1 section 4.3, J-SET-11 to J-SET-14, comparison D only. */
    private static final List<String> DECISION_STRIKE_PATHS = List.of(
            "V002Session$DecisionSnapshot.input.entry.sides[].contractTrace.listing.selected.strikes[]",
            "V002Session$DecisionSnapshot.input.entry.sides[].contractTrace.listing.assessments[].listing.strikes[]",
            "V002Session$DecisionIdentity.input.snapshot.entry.sides[].contractTrace.listing.selected.strikes[]",
            "V002Session$DecisionIdentity.input.snapshot.entry.sides[].contractTrace.listing.assessments[]"
                    + ".listing.strikes[]");

    static final List<Rule> RULES = rules();

    private static List<Rule> rules() {
        var out = new ArrayList<Rule>();
        out.add(count("X-SESSION-JOURNAL-COUNT", C_B, "session.result.journalRecords"));
        out.add(count("X-RESULT-JOURNAL-COUNT", C, "result.journalRecords"));
        out.add(rowOrdinal("O-ROW-SESSION-LIFECYCLE-ORDINAL", "session.finalAccounting.lifecycleOrdinal",
                "a V002Session$LifecycleIdentity record"));
        out.add(rowOrdinal("O-ROW-DECISION-JOURNAL-ORDINAL", "decision.journalOrdinal",
                "the V002Session$DecisionSnapshot record of the same nominal time"));
        entryBlock(out, ROW_BLOCK, true);
        for (var block : JOURNAL_BLOCKS) entryBlock(out, block, false);
        IDENTIFIERS.forEach((path, role) -> out.add(new Rule("M-" + path, ALL, path, Method.IDENTIFIER, Status.ACTIVE,
                Basis.PARENT_CATEGORY, "The " + role + " identifier of each run, one to one", "parent 2.2 items 1 and 2",
                "none: identity only", "each side must hold exactly its own declared " + role + " value, in every record"
                        + " whether paired or not; a foreign value in this field is invalid evidence; the field"
                        + " elsewhere or the value inside other text is compared literally",
                "c01IdentifiersMapOnlyOnListedFields")));
        for (var path : ORDINAL_PATHS)
            out.add(new Rule("O-" + path, C_D, "journal:" + path, Method.ORDINAL, Status.ACTIVE, Basis.PARENT_CATEGORY,
                    "Journal position of another record", "parent 2.2 item 3; 2.3 sequence numbers",
                    "none: the pointed-to records are compared themselves",
                    "an integer naming " + target(path) + " of the same journal, else invalid evidence in every"
                            + " comparison; equal only if both name the same pair",
                    "c06dOrdinalsMustPointAtAlignedRecords"));
        out.add(new Rule("R-ENTRY-VALUATION", C, VALUATION, Method.OMIT_RECORD, Status.ACTIVE, Basis.PARENT_CATEGORY,
                "Valuation requested by entry candidate selection, which a fixed-entry replay does not run",
                "parent 2.2 item 4; C1 9",
                "the valuation is the one the omitted entry block names; held-check valuations are never omitted",
                "reference only; exactly one decision snapshot with the same nominal and cutoff, with an entry block,"
                        + " state SEEK and no exit check; exactly one assessment for it; nominal not after the entry"
                        + " decision; its snapshot identity equals entry.valuationIdentity, or neither exists and a side"
                        + " waits for a valuation; the replay has no assessment for that decision",
                "c08OnlyTheValuationOfEntrySelectionIsOmitted"));
        out.add(new Rule("R-ENTRY-MATCH-ADVANCE", C, "journal:V002Session$WindowAttempt", Method.OMIT_RECORD,
                Status.WITHDRAWN, Basis.PARENT_CATEGORY,
                "Withdrawn: the replay steps the clock at the original entry orders' instants", "C1 9",
                "none: nothing is omitted", "never applied", "theWithdrawnEmptyStepRuleIsNeverApplied"));
        out.add(new Rule("R-EXPERIMENT-IDENTITY", C, EXPERIMENT_IDENTITY, Method.OMIT_RECORD, Status.ACTIVE,
                Basis.C1_EXPLICIT, "Replay-only record naming the experiment and arm", "C1 7", "none: identity only",
                "no record in the reference and exactly one in the replay; the whole record except its ordinal equals"
                        + " the accepted schema; it stands between SupplementIdentity and SessionContext, after Identity"
                        + " and RunIdentity, with consecutive ordinals", "c05TheExperimentRecordIsExact"));
        int number = 0;
        for (var path : LISTING_STRIKE_PATHS) out.add(set(++number, C_D, path, "C1 4.2"));
        for (var path : DECISION_STRIKE_PATHS) out.add(set(++number, Set.of(Comparison.D), path, "C1 4.3"));
        for (var i = 0; i < 2; i++) {
            var path = "decision.entry.sides[].contractTrace.listing."
                    + (i == 0 ? "selected.strikes[]" : "assessments[].listing.strikes[]");
            out.add(new Rule(i == 0 ? "U-ENTRY-SELECTED-STRIKES" : "U-ENTRY-ASSESSED-STRIKES", ALL, path,
                    Method.UNORDERED, Status.ACTIVE, Basis.PARENT_EXPLICIT, "Strike set", "parent 2.3; C1 4.1",
                    "none: a set", SET_VALIDATION, "c06bSetsAllowOrderOnly"));
        }
        return List.copyOf(out);
    }

    private static String target(String path) {
        var to = ORDINAL_TARGETS.get("journal:" + path);
        if (to.contains(SELF)) return "the record itself";
        return to.isEmpty() ? "a record" : "a record of type " + String.join(" or ", new java.util.TreeSet<>(to));
    }

    private static final String SET_VALIDATION =
            "numbers only, no duplicate, in every record of either side whether paired or not; equal cardinality and"
                    + " exact members, typed copy equal to the input";

    private static Rule set(int number, Set<Comparison> comparisons, String path, String authority) {
        return new Rule("J-SET-" + (number < 10 ? "0" : "") + number, comparisons, "journal:" + path, Method.UNORDERED,
                Status.ACTIVE, Basis.C1_EXPLICIT, "Copy of the Listing.strikes Java set", authority,
                "none: no consumer depends on the order", SET_VALIDATION, comparisons.equals(Set.of(Comparison.D))
                        ? "decisionStrikeOrderIsSetAsideOnlyByComparisonD" : "c06bSetsAllowOrderOnly");
    }

    private static Rule count(String id, Set<Comparison> comparisons, String path) {
        return new Rule(id, comparisons, path, Method.COUNT, Status.ACTIVE, Basis.PARENT_CATEGORY,
                "Number of journal records; a replay writes no entry-selection records", "parent 2.2 item 3; C1 9",
                "none: a count of evidence records",
                "a non-negative integer on both sides, equal to the record count of each side's journal where that"
                        + " journal is retained, else invalid evidence; unreconciled sides are reported",
                "c07CountsReconcileWithTheJournals");
    }

    private static Rule rowOrdinal(String id, String path, String target) {
        return new Rule(id, C_B, path, Method.ROW_ORDINAL, Status.ACTIVE, Basis.PARENT_CATEGORY,
                "Journal position of another record", "parent 2.2 item 3; 2.3 sequence numbers; C1 9",
                "none: the pointed-to record is compared itself",
                "a positive integer naming " + target + " of its own journal; both sides name the same pair; decision"
                        + " ordinals increase; without a retained journal only the integer and order are checked",
                "c06dOrdinalsMustPointAtAlignedRecords");
    }

    private static void entryBlock(List<Rule> out, String block, boolean row) {
        var fields = new LinkedHashMap<String, String>();
        fields.put("reason", "equals the record's own reason, which is compared with the replay");
        fields.put("selected", "equals the record's own storedEntry, which is compared with the replay; one side's"
                + " entry equals it");
        fields.put("valuationIdentity", "equals selected.valuationIdentity when an entry is selected; ties the omitted"
                + " valuation to the block");
        fields.put("sides", "selection candidates, traces and gate results; only the known side fields are accepted");
        fields.put("globalSteps", "selection gate results");
        fields.put("authorizationSteps", "selection gate results");
        fields.put("sideSelectionRule", "which side the selection preferred");
        if (row) fields.put("sideSteps", "selection gate results derived from the sides");
        fields.forEach((field, why) -> out.add(new Rule("S-" + block + "." + field, C, block + "." + field,
                Method.ENTRY_BLOCK, Status.ACTIVE, Basis.PARENT_CATEGORY,
                "Entry selection is not rerun by a fixed-entry replay: " + why, "parent 2.2 item 4; parent 5; C1 9",
                field.equals("reason") || field.equals("selected") ? "compared through the record's own field"
                        : "written only by entry selection and read by no later step",
                "reference only, state SEEK, no exit check, replay entry explicit null and the block's fields all"
                        + " registered; every non-null block of either side is first validated whole and recursively"
                        + " against the production entry-selection schema, and a journal block against its typed copy;"
                        + " a replay block that is written is compared field by field",
                "c08TheEntryBlockIsValidatedFieldByField")));
    }

    static List<Map<String, Object>> ruleDocument() {
        return RULES.stream().map(rule -> {
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("id", rule.id());
            out.put("comparisons", rule.comparisons().stream().sorted().map(Enum::name).toList());
            out.put("fieldPath", rule.path());
            out.put("method", rule.method().name());
            out.put("status", rule.status().name());
            out.put("basis", rule.basis().name());
            out.put("reason", rule.reason());
            out.put("authority", rule.authority());
            out.put("behaviorRelevance", rule.behaviorRelevance());
            out.put("validation", rule.validation());
            out.put("controlledTest", rule.test());
            return out;
        }).toList();
    }

    /**
     * Supplement C3: the G6b reconciliation of the replay's added clock records. It adds a validation and changes no
     * rule: nothing is excluded, mapped by constant or tolerated. X-RESULT-JOURNAL-COUNT stays comparison C only and
     * X-SESSION-JOURNAL-COUNT keeps its scope; neither can replace this reconciliation.
     */
    static Map<String, Object> clockReconciliation() {
        var out = new LinkedHashMap<String, Object>();
        out.put("gate", "G6b");
        out.put("comparison", Comparison.B.name());
        out.put("arms", ExpAQ1Plan.TREATMENTS.stream().map(Enum::name).toList());
        out.put("sessions", ExpAQ1Plan.VERIFICATION.stream().map(Object::toString).toList());
        out.put("expectedSet", "derived and stored before the corrected journal is read, from original session and"
                + " decision records, the recorded configuration and the LEDGER_ONLY inputs; kinds A decision grid,"
                + " B reports, C input availability, D order expiry, E close and horizon, F closing orders, G none");
        out.put("entryOrderOutcomes", List.of("FILLED_AT_FIRST_MATCH", "EXPIRED_UNFILLED"));
        out.put("pairRecords", List.of(ExpAQ1Clock.ATTEMPT, ExpAQ1Clock.EVIDENCE));
        out.put("pairValidation", "exactly one adjacent attempt and completion evidence per new first match, directly"
                + " after a completion record; header R2 MODELED schema 2 with explicit nulls and no structured map;"
                + " six attempt and twenty-two evidence fields; typed copy reconstructs the record; receipt sequences,"
                + " watermarks, next decision and state exact; no outside position points into a pair; every other"
                + " attempt between first submission and last report is scheduled");
        out.put("fields", List.of(
                clockField("C3-JOURNAL-COUNT",
                        "corrected equals the journal; corrected minus validated added equals the original; the original"
                                + " of A1 is the retained session row, labelled " + ExpAQ1A1.LABEL,
                        "result.journalRecords", "session.result.journalRecords"),
                clockField("C3-DECISION-ORDINAL",
                        "corrected minus added records before it equals the original, and that number is twice the new"
                                + " first matches before the decision cutoff",
                        "decision.journalOrdinal"),
                clockField("C3-LIFECYCLE-ORDINAL",
                        "corrected minus added records before it equals the original; a null finalAccounting stops",
                        "session.finalAccounting.lifecycleOrdinal")));
        out.put("test", "ExpAQ1ClockReconciliationTest");
        return out;
    }

    /** An ordered map: these entries are digested as written, so their key order is part of the register. */
    private static Map<String, Object> clockField(String id, String rule, String... paths) {
        var out = new LinkedHashMap<String, Object>();
        out.put("id", id);
        out.put("rule", rule);
        out.put("paths", List.of(paths));
        return out;
    }

    /** The bytes the digest is taken over: compact Jackson JSON of revision, frozen documents and rules. */
    static byte[] digestedBytes() {
        var out = new LinkedHashMap<String, Object>();
        out.put("revision", ExpAQ1Contract.REGISTER_REVISION);
        out.put("contract", ExpAQ1Contract.identity());
        var schema = new LinkedHashMap<String, Object>();
        schema.put("version", ExpAQ1Schema.version());
        schema.put("sha256", ExpAQ1Schema.sha256());
        out.put("documentSchema", schema);
        var checks = new LinkedHashMap<String, Object>();
        REFERENCE_CHECKS.forEach((path, to) -> checks.put(path, new java.util.TreeSet<>(to)));
        out.put("referenceChecks", checks);
        out.put("rules", ruleDocument());
        // Every map here is ordered and every set sorted: the digest must not depend on the process.
        out.put("clockReconciliation", ExpAQ1Compare.JSON.valueToTree(clockReconciliation()));
        try {
            return ExpAQ1Compare.JSON.writeValueAsBytes(out);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    static String sha256() {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(digestedBytes()));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
