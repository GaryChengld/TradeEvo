package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import java.util.function.Consumer;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.ControlledRun;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalObservations;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Supplement C3 closeout, on synthetic days only: where kind C instants come from, what the G7 clock explanation
 * reports when it cannot be established, the G8 check of the U4 stage 2 determination, and what W1 damage 5b leaves
 * unchanged. -Dexpaq1.closeout=dir keeps the mutation record.
 */
class ExpAQ1CloseoutTest {
    @TempDir Path temporary;

    private static final java.time.LocalDate DATE = ExampleFixture.DATE;

    private record Run(Path root, ExpAQ1Evidence.Records records, Path journal) {}

    private final HistoricalRunConfig config =
            ExpAQ1ClockEvidenceTest.config(ExpAQ1ClockEvidenceTest.SCENARIOS.getFirst().firstMatchDelay());
    private final ExpAQ1ClockEvidenceTest.Day1 day =
            ExpAQ1ClockEvidenceTest.day(ExpAQ1ClockEvidenceTest.SCENARIOS.getFirst(), config);

    // ---------------------------------------------------------------- kind C: availability the run receives

    @Test void kindCIsThePreparedAvailabilityThatTheOriginalReplayAttempted() throws Exception {
        var history = day.prepared().history();
        var vix = List.copyOf(history.vix());
        var bars = List.copyOf(history.bars());
        var current = new TreeSet<>(ExpAQ1Clock.inputTimes(day.archive(), day.prepared()));
        // Deriving reads the preparation and changes nothing the session is run from.
        assertThat(history.vix()).containsExactlyElementsOf(vix);
        assertThat(history.bars()).containsExactlyElementsOf(bars);
        assertThat(vix).allSatisfy(p -> assertThat(p.available()).isEqualTo(p.observed().plusSeconds(30)));

        var original = replay(entry(), false, ExitArm.A0_CONTROL, "original");
        var attempted = watermarks(original.journal());
        var horizon = attempted.last();
        assertThat(attempted).containsAll(current.headSet(horizon, true));

        var superseded = superseded(day);
        var never = new TreeSet<>(superseded.headSet(horizon, true));
        never.removeAll(attempted);
        var lateVix = new TreeSet<Instant>();
        vix.forEach(p -> lateVix.add(p.observed().plusSeconds(90)));
        System.out.println("VIX superseded=" + superseded.size() + " neverAttempted=" + never.size() + " current="
                + current.size() + " readings=" + vix.size() + " first=" + never.first() + " last=" + never.last());
        assertThat(never).hasSize(78).isSubsetOf(lateVix);
    }

    /** The replay of EXP-V002-A-Q1 builds its inputs with the unverified-label mode, which models VIX at +90 s. */
    @Test void underTheHistoricalReplayLabelsBothFormsGiveTheSameInstants() {
        var eligibility = new V001HistoricalInputs.Eligibility(ExampleFixture.SERIES, at("09:00"), "synthetic");
        var official = new V001HistoricalInputs.Official(ExampleFixture.SERIES, new java.math.BigDecimal("6000"),
                at("16:00"), at("16:20"), "synthetic");
        V001HistoricalInputs.LegModel model = (spot, v, time, leg) -> new java.math.BigDecimal("2.00");
        var input = V001HistoricalRunner.exploratoryInput(DATE, day.archive(), "synthetic", eligibility, official,
                Map.of());
        var exploratory = new ExpAQ1ClockEvidenceTest.Day1(day.archive(), V001HistoricalInputs.prepare(
                ExpAQ1ClockEvidenceTest.CALENDAR, input, config, model, "synthetic"));

        assertThat(exploratory.prepared().history().vix()).hasSize(78)
                .allSatisfy(p -> assertThat(p.available()).isEqualTo(p.observed().plusSeconds(90)));
        assertThat(ExpAQ1Clock.inputTimes(exploratory.archive(), exploratory.prepared()))
                .isEqualTo(superseded(exploratory));
    }

    /** The kind C derivation as first written, kept only to show what it gave: the archive projected on its own. */
    private static TreeSet<Instant> superseded(ExpAQ1ClockEvidenceTest.Day1 day) {
        var prepared = day.prepared();
        var out = new TreeSet<Instant>();
        for (var listing : prepared.history().listings()) out.add(listing.available());
        for (var snapshot : prepared.history().snapshots()) out.add(snapshot.completed());
        if (prepared.settlement() != null) out.add(prepared.settlement().available());
        var projection = HistoricalObservations.project(day.archive(), prepared.day(), new V002Journal(),
                com.tradeevo.strategies.spxv002.V002Inputs.Evidence.MODELED);
        for (var row : ControlledRun.historicalMarketInputs(projection)) out.add(row.available());
        for (var row : HistoricalObservations.archiveObservations(prepared.day(), projection.addRows(), null))
            if (row.modeledVisibility() != null) out.add(row.modeledVisibility());
        return out;
    }

    // ---------------------------------------------------------------- the G7 clock explanation

    @Test void theG7ClockExplanationIsNotEstablishedWithoutValidatedRecords() throws Exception {
        var entry = entry();
        var corrected = replay(entry, true, ExitArm.A2_NO_HARVEST, "corrected");
        var session = corrected.records().row(DATE);
        var decisions = corrected.records().decisions(DATE);
        var inputs = ExpAQ1Clock.inputTimes(day.archive(), day.prepared());

        var established = ExpAQ1Clock.explain("unit", session, decisions, inputs, corrected.journal());
        assertThat(established.path("status").asText()).isEqualTo(ExpAQ1Clock.VALIDATED);

        // The orders call for pairs and the journal holds none: the journal of the replay on the original clock.
        var original = replay(entry, false, ExitArm.A2_NO_HARVEST, "original");
        var absent = ExpAQ1Clock.explain("unit", session, decisions, inputs, original.journal());
        assertThat(absent.path("status").asText()).isEqualTo(ExpAQ1Clock.NOT_ESTABLISHED);
        assertThat(absent.path("expectedAdded").asInt()).isPositive();
        assertThat(absent.path("validatedAdded").asInt()).isZero();
        assertThat(absent.path("failures").toString()).contains("PAIR_MISSING");

        // No expected set at all.
        var unresolved = ExpAQ1Clock.explain("unit", session, decisions, Set.of(), corrected.journal());
        assertThat(unresolved.path("status").asText()).isEqualTo(ExpAQ1Clock.NOT_ESTABLISHED);
        assertThat(unresolved.path("reason").asText()).contains("UNRESOLVED_SCHEDULING_EVIDENCE",
                "no input availability instants");

        // The explanation is evidence: it never carries a disposition.
        for (var explanation : List.of(established, absent, unresolved))
            assertThat(explanation.has("case") || explanation.has("disposition")).isFalse();
    }

    // ---------------------------------------------------------------- the G8 check of U4 stage 2

    @Test void g8RefusesAU4DeterminationThatIsNotEstablished() throws Exception {
        var prior = new LinkedHashMap<ExpAQ1Plan.Stage, Path>();
        for (var stage : List.of(ExpAQ1Plan.Stage.G5, ExpAQ1Plan.Stage.G6A, ExpAQ1Plan.Stage.G6C)) {
            var directory = Files.createDirectory(temporary.resolve(stage.name()));
            Files.writeString(directory.resolve("receipt.json"), "{\"stage\":\"" + stage + "\"}");
            prior.put(stage, directory);
        }
        var binding = new ExpAQ1.Binding("a".repeat(40), "e".repeat(64));

        ExpAQ1U4.require(determination(binding, prior, "established", body -> {}), binding, prior);
        assertThatThrownBy(() -> ExpAQ1U4.require(determination(binding, prior, "not-established",
                body -> body.put("determination", "U4_HISTORICAL_CONDITIONS_NOT_ESTABLISHED")), binding, prior))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("G8 is closed: the U4 record's determination is missing or differs");
    }

    private ExpAQ1U4.Record determination(ExpAQ1.Binding binding, Map<ExpAQ1Plan.Stage, Path> prior, String name,
            Consumer<ObjectNode> change) throws IOException {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        binding.fields().forEach(out::put);
        out.put("recordType", ExpAQ1U4.RECORD_TYPE).put("issuedBy", "COORDINATOR").put("stage1", ExpAQ1U4.STAGE1)
                .put("determination", ExpAQ1U4.STAGE2).put("coordinatorDecisionReference", "synthetic decision");
        for (var stage : prior.entrySet())
            out.put(stage.getKey().name().toLowerCase(java.util.Locale.ROOT) + "ReceiptSha256",
                    ExpAReplay.sha256(stage.getValue().resolve("receipt.json")));
        change.accept(out);
        var path = temporary.resolve(name + ".json");
        Files.writeString(path, out.toString());
        return new ExpAQ1U4.Record(path, ExpAReplay.sha256(path));
    }

    // ---------------------------------------------------------------- W1 damage 5b: the accepted limitation

    /** One record's content replaced, count and order kept: no retained file changes and G6b cannot see it. */
    @Test void damage5bChangesOneUnreflectedRecordAndNoRetainedFile() throws Exception {
        var its = ExpAQ1ClockEvidenceTest.day(ExpAQ1ClockEvidenceTest.SCENARIOS.get(2), config);
        var full = run(its, null, "5b-full");
        var entry = FixedEntry.from(full.records().row(DATE), full.records().decisions(DATE));
        var original = run(its, new FixedEntry.Experiment(ExitArm.A2_NO_HARVEST, entry, "EXP-V002-A-Q1", false),
                "5b-original");
        var corrected = run(its, new FixedEntry.Experiment(ExitArm.A2_NO_HARVEST, entry, "EXP-V002-A-Q1", true),
                "5b-corrected");
        var expected = ExpAQ1Clock.derive("5b", original.records().row(DATE), original.records().decisions(DATE),
                ExpAQ1Clock.inputTimes(its.archive(), its.prepared()));
        Files.delete(original.journal());
        var clean = compare(expected, original, corrected.records());
        assertThat(clean.differences()).isEmpty();

        // Streamed: a whole journal as trees does not fit the test heap. Only the two records are held.
        long evidence = clean.clockReconciliation().path("pairs").path(1).path("attemptOrdinal").asLong() + 1;
        var boundaries = new ArrayList<ObjectNode>();
        ExpAQ1Compare.stream(corrected.journal(), (index, record) -> {
            if (boundaries.size() < 2 && record.path("ordinal").asLong() > evidence
                    && record.path("inputType").asText().endsWith("ProjectionBoundary"))
                boundaries.add(record.deepCopy());
        });
        var before = boundaries.get(0);
        var after = boundaries.get(1).deepCopy();
        after.put("ordinal", before.path("ordinal").asLong());
        assertThat(after).isNotEqualTo(before);

        var mutatedRoot = copy(corrected.root(), temporary.resolve("5b-mutated"));
        var mutatedJournal = mutatedRoot.resolve(corrected.root().relativize(corrected.journal()));
        try (var generator = ExpAQ1Compare.JSON.getFactory().createGenerator(mutatedJournal.toFile(),
                com.fasterxml.jackson.core.JsonEncoding.UTF8)) {
            generator.writeStartArray();
            ExpAQ1Compare.stream(corrected.journal(), (index, record) -> ExpAQ1Compare.JSON.writeTree(generator,
                    record.path("ordinal").asLong() == before.path("ordinal").asLong() ? after : record));
            generator.writeEndArray();
        }
        var mutated = ExpAQ1Evidence.records(mutatedRoot, Set.of(DATE));

        // Every retained file is byte for byte what the run wrote; only the journal differs, in one record.
        var retained = hashes(corrected.root(), corrected.journal());
        assertThat(hashes(mutatedRoot, mutatedJournal)).isEqualTo(retained).hasSizeGreaterThanOrEqualTo(5);
        var written = fingerprints(corrected.journal());
        var rewritten = fingerprints(mutatedJournal);
        assertThat(rewritten).hasSameSizeAs(written);
        var changed = java.util.stream.IntStream.range(0, written.size())
                .filter(i -> !written.get(i).equals(rewritten.get(i))).boxed().toList();
        assertThat(changed).containsExactly((int) before.path("ordinal").asLong() - 1);

        var seen = compare(expected, original, mutated);
        assertThat(seen.differences()).isEmpty();
        assertThat(seen.clockReconciliation().path("status").asText()).isEqualTo(ExpAQ1Clock.RECONCILED);

        var kept = System.getProperty("expaq1.closeout");
        if (kept != null) {
            var report = ExpAQ1Compare.JSON.createObjectNode().put("case", "damage 5b")
                    .put("outcome", "NOT_DETECTABLE_WITHIN_RETAINED_SCOPE").put("journalRecords", written.size())
                    .put("changedRecords", changed.size()).put("changedOrdinal", before.path("ordinal").asLong())
                    .put("completeOriginalJournalEquivalence", "NOT_ASSESSABLE");
            report.set("before", before);
            report.set("after", after);
            report.set("retainedFilesUnchanged", ExpAQ1Compare.JSON.valueToTree(retained));
            report.set("clockReconciliation", seen.clockReconciliation());
            Files.writeString(Path.of(kept).resolve("damage-5b-mutation.json"),
                    ExpAQ1Compare.JSON.writerWithDefaultPrettyPrinter().writeValueAsString(report),
                    StandardOpenOption.CREATE_NEW);
        }
    }

    private static ExpAQ1Compare compare(ObjectNode expected, Run original, ExpAQ1Evidence.Records corrected)
            throws IOException {
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, original.records().identity(DATE),
                corrected.identity(DATE)).clock(expected);
        compare.unit(original.records(), corrected, DATE, false);
        return compare;
    }

    private static Path copy(Path from, Path to) throws IOException {
        try (var files = Files.walk(from)) {
            for (var file : files.toList()) {
                var target = to.resolve(from.relativize(file));
                if (Files.isDirectory(file)) Files.createDirectories(target);
                else Files.copy(file, target);
            }
        }
        return to;
    }

    /** One digest a record, in journal order. */
    private static List<String> fingerprints(Path journal) throws IOException {
        var out = new ArrayList<String>();
        ExpAQ1Compare.stream(journal, (index, record) -> out.add(UUID.nameUUIDFromBytes(
                record.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8)).toString()));
        return out;
    }

    /** Every file of a run but its journal, by path within the run. */
    private static Map<String, String> hashes(Path root, Path journal) throws IOException {
        var out = new TreeMap<String, String>();
        try (var files = Files.walk(root)) {
            for (var file : files.filter(Files::isRegularFile).toList())
                if (!file.equals(journal))
                    out.put(root.relativize(file).toString().replace('\\', '/'), ExpAReplay.sha256(file));
        }
        return out;
    }

    // ---------------------------------------------------------------- synthetic replays

    private static Instant at(String time) {
        return new SessionInputs.CalendarDay(DATE, SessionInputs.Day.NORMAL).at(java.time.LocalTime.parse(time));
    }

    private FixedEntry entry() throws IOException {
        var full = run(day, null, "full");
        return FixedEntry.from(full.records().row(DATE), full.records().decisions(DATE));
    }

    private Run replay(FixedEntry entry, boolean entryClock, ExitArm arm, String name) throws IOException {
        return run(day, new FixedEntry.Experiment(arm, entry, "EXP-V002-A-Q1", entryClock), name);
    }

    private Run run(ExpAQ1ClockEvidenceTest.Day1 on, FixedEntry.Experiment experiment, String name) throws IOException {
        var root = Files.createDirectories(temporary.resolve(name));
        var identity = new V002Journal.Identity("V002", "r5",
                com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT, "a".repeat(40), "fixture",
                Map.of("pricing", config.model().provenance()), Variant.E0_H, V002Journal.effectiveParameters());
        var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity,
                new SessionContext(on.prepared().day(), SessionInputs.CLOSE, null, "synthetic"),
                on.prepared().series(), config, on.prepared().day().at(SessionInputs.CLOSE).plusSeconds(1200));
        var journal = new V002Journal();
        var store = new RunArtifactStore(root, ExpAQ1Compare.JSON_WRITER);
        store.save(binding.runId().toString(), "v001-preparation", Map.of("provenance", on.prepared().provenance(),
                "coverageIssues", on.prepared().issues(), "pricingEvidence", on.prepared().pricingEvidence()));
        var result = HistoricalRun.runPrepared(binding, on.archive(), null, on.prepared().history(),
                on.prepared().settlement(), journal, store, experiment);
        try (var sessions = Files.newBufferedWriter(root.resolve("sessions.jsonl"), StandardOpenOption.CREATE_NEW);
             var decisions = Files.newBufferedWriter(root.resolve("decisions.jsonl"), StandardOpenOption.CREATE_NEW)) {
            V002HistoricalPopulation.summarize(sessions, decisions, result, journal);
        }
        var records = ExpAQ1Evidence.records(root, Set.of(DATE));
        return new Run(root, records, records.artifact(DATE, "v002-journal"));
    }

    private static TreeSet<Instant> watermarks(Path journal) throws IOException {
        var out = new TreeSet<Instant>();
        ExpAQ1Compare.stream(journal, (index, record) -> {
            if (record.path("inputType").asText().equals(ExpAQ1Clock.ATTEMPT))
                out.add(Instant.parse(record.path("input").path("requestedWatermark").asText()));
        });
        return out;
    }
}
