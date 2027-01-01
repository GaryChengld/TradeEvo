package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** The population loop itself, over one synthetic session: no historical input is read. */
class CorrectedRunLoopTest {
    @TempDir Path temp;

    private V002HistoricalPopulation.Population population() throws IOException, NoSuchAlgorithmException {
        var mapper = VixQ1SessionDay.MAPPER;
        var date = ExampleFixture.DATE;
        var id = "SPXW:" + date + ":PM";
        var bytes = mapper.writeValueAsBytes(VixQ1SessionDay.archive(VixQ1SessionDay.flat()));
        Files.write(temp.resolve(date + ".json"), bytes);
        var data = mapper.createObjectNode();
        data.putObject("dates").putObject(date.toString())
                .put("archiveSha256", HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)));
        data.putObject("series").putObject(date.toString()).put("seriesId", id).put("expiration", date.toString())
                .put("expirationType", "PM").put("status", "MATCHED_RETROSPECTIVE").put("archiveResponseSha256", "r");
        var modeled = mapper.createObjectNode();
        modeled.putObject(date.toString()).put("seriesId", id).put("expiration", date.toString())
                .put("expirationType", "PM").put("status", "RULE_BASED_MODELED").put("zone", "America/New_York")
                .put("modeledAvailableAt", date + "T09:30:00").put("rule", "synthetic")
                .put("retrospectiveReconciliation", "MATCHED");
        ObjectNode settlements = mapper.createObjectNode();
        settlements.putObject("dates").putObject(date.toString()).put("seriesId", id)
                .put("valueSource", "OFFICIAL_CBOE_SPXW_SPX").put("availabilitySource", "MODELED_EXPIRATION_PLUS_1200S")
                .put("archiveResponseSha256", "r").put("value", "6000");
        var ledger = mapper.createObjectNode().put("schema", "v001-r5-proposed-exploratory-vix-quality-1")
                .put("status", "PROPOSED_OD_H05").put("scope", "EXPLORATORY_HISTORICAL_MODEL_EVALUATION")
                .put("populationSha256", "p").put("rowIdentity", "SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL");
        ledger.putObject("datesWithFlags");
        return new V002HistoricalPopulation.Population(data, modeled, settlements,
                ExploratoryVixQuality.parse(ledger, data.required("dates"), "p"),
                new V001HistoricalInputs.Calendar("synthetic", "synthetic", new TreeMap<>(Map.of(date, Day.NORMAL))),
                VixQ1SessionDay.config());
    }

    @Test void theCorrectedLoopRunsFourVariantsAndLogsEachUnit() throws Exception {
        var population = population();
        var output = Files.createDirectory(temp.resolve("corrected"));
        V002HistoricalPopulation.runPopulation(population, temp, output, "a".repeat(40), VixInputPolicy.VIX_Q1);
        assertThat(Files.readAllLines(output.resolve("sessions.jsonl"))).hasSize(4)
                .allMatch(line -> line.contains("\"disposition\":\"COMPLETED\""));
        assertThat(Files.readAllLines(output.resolve("storage-monitoring.jsonl"))).hasSize(4)
                .last().asString().contains("\"completedUnits\":4", "\"variant\":\"E0_H\"");
        assertThat(output.resolve("completion.json")).exists();
        assertThat(output.resolve("incomplete.json")).doesNotExist();
    }

    @Test void theLedgerOnlyLoopKeepsItsEarlierOutputs() throws Exception {
        var population = population();
        var output = Files.createDirectory(temp.resolve("legacy"));
        V002HistoricalPopulation.runPopulation(population, temp, output, "a".repeat(40), VixInputPolicy.LEDGER_ONLY);
        try (var files = Files.list(output)) {
            assertThat(files.map(f -> f.getFileName().toString()))
                    .containsExactlyInAnyOrder("completion.json", "decisions.jsonl", "runs", "sessions.jsonl");
        }
    }
}
