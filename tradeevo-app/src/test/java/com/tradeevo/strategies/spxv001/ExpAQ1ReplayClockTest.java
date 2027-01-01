package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.strategies.spxv002.ExitArm;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * What the replay-clock correction does to Comparison B (C2 section 5.4). The original treatment runs replayed
 * without it; every new run replays with it. Synthetic session only.
 */
class ExpAQ1ReplayClockTest {
    @TempDir Path temp;

    @Test void theCorrectedClockChangesTheComparedJournalCountAndNothingElseThatIsJudged() throws Exception {
        var population = ExpAQ1PipelineTest.population(temp, VixQ1SessionDay.flat());
        var reference = temp.resolve("reference");
        ExpAQ1PipelineTest.referenceRun(population, temp, reference);
        var before = temp.resolve("without");
        var after = temp.resolve("with");
        ExpAQ1PipelineTest.originals(population, temp, reference, before, false);
        ExpAQ1PipelineTest.originals(population, temp, reference, after, true);
        var date = ExampleFixture.DATE;
        for (var arm : new ExitArm[] {ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST, ExitArm.A3_HOLD}) {
            var original = ExpAQ1Evidence.records(before.resolve(arm.name()), Set.of(date));
            var corrected = ExpAQ1Evidence.records(after.resolve(arm.name()), Set.of(date));
            // As at G6b: no original journal.
            var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, original.identity(date),
                    corrected.identity(date));
            compare.unit(original, corrected, date, false);
            var paths = new TreeSet<String>();
            compare.differences().forEach(d -> paths.add(d.path()));
            System.out.println("REPLAY_CLOCK " + arm + " " + compare.differences());
            assertThat(paths).as(arm.name()).containsExactly("result.journalRecords");
            // What the two more records are: one more runtime advance to the entry order's matching step.
            var more = types(after.resolve(arm.name()), corrected, date);
            types(before.resolve(arm.name()), original, date).forEach((type, n) -> more.merge(type, -n, Integer::sum));
            more.values().removeIf(n -> n == 0);
            assertThat(more).as(arm.name())
                    .isEqualTo(Map.of("V002Session$WindowAttempt", 1, "V002Session$AdvanceEvidence", 1));
        }
    }

    private static Map<String, Integer> types(Path armDir, ExpAQ1Evidence.Records records, LocalDate date)
            throws IOException {
        var runId = UUID.fromString(records.row(date).required("runId").asText());
        var journal = V002HistoricalPopulation.unitDirectory(armDir, runId).resolve("artifacts/v002-journal.json");
        var out = new TreeMap<String, Integer>();
        // One record at a time: the whole journal as one tree does not fit the test heap.
        try (var parser = ExpAQ1Compare.JSON.createParser(journal.toFile())) {
            parser.nextToken();
            while (parser.nextToken() == JsonToken.START_OBJECT) {
                var type = ExpAQ1Compare.JSON.<JsonNode>readTree(parser).required("inputType").asText();
                out.merge(type.substring(type.lastIndexOf('.') + 1), 1, Integer::sum);
            }
        }
        return out;
    }
}
