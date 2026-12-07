package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;

/** E023 configuration contract: legacy compatibility, strict CREDIT validation, and the 12 candidate configurations. */
class OdteSettingsCreditTest {

    private static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    private static final String[] CELLS = {"a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"};
    private static final String CREDIT = "'strikeSelection':'CREDIT','targetCredit':1.10,'creditBandLow':1.00,'creditBandHigh':1.20";

    private static List<String> errors(String settings) {
        return OdteSettings.errors(json(settings));
    }

    private static ObjectNode tree(Path p) throws Exception {
        return (ObjectNode) AppTestSupport.MAPPER.readTree(p.toFile());
    }

    // ---- legacy compatibility ----

    @Test
    void oldConfigurationsNeedNoNewFieldAndDefaultToTheHistoricalBehaviour() {
        assertThat(errors("{'points':{'a':1}}")).isEmpty();
        OdteSettings s = OdteFixtures.settings("{'points':{}}");
        assertThat(s.strikeSelection()).isEqualTo(StrikeSelection.DELTA);
        assertThat(s.exitTriggerBasis()).isEqualTo(ExitTriggerBasis.MARK);
        assertThat(s.shortDelta()).isEqualTo(0.10); // the historical parser default is untouched
        assertThat(s.targetCredit()).isNaN();
    }

    @Test
    void explicitDeltaAndMarkAreAccepted() {
        assertThat(errors("{'points':{},'strikeSelection':'DELTA','exitTriggerBasis':'MARK','shortDelta':0.1}")).isEmpty();
    }

    @Test
    void v3AndV25ConfigurationsStillLoadAndAreDeltaAndMark() throws Exception {
        List<Path> files = new ArrayList<>();
        files.add(DIR.resolve("odte-spx-credit-spread.json"));
        for (String c : CELLS) {
            files.add(DIR.resolve("experiments/E022/v25-" + c + ".json"));
        }
        for (Path f : files) {
            JsonNode settings = tree(f).get("settings");
            assertThat(OdteSettings.errors(settings)).as(f.toString()).isEmpty();
            OdteSettings s = OdteSettings.parse(settings);
            assertThat(s.strikeSelection()).as(f.toString()).isEqualTo(StrikeSelection.DELTA);
            assertThat(s.exitTriggerBasis()).isEqualTo(ExitTriggerBasis.MARK);
            assertThat(s.shortDelta()).isEqualTo(0.1);
            assertThat(s.commission()).isZero();
            assertThat(s.slippage()).isEqualTo(0.05);
        }
    }

    // ---- CREDIT validation ----

    @Test
    void creditWithoutShortDeltaLoads() {
        assertThat(errors("{'points':{}," + CREDIT + "}")).isEmpty();
        OdteSettings s = OdteFixtures.settings("{'points':{}," + CREDIT + "}");
        assertThat(s.strikeSelection()).isEqualTo(StrikeSelection.CREDIT);
        assertThat(s.targetCredit()).isEqualTo(1.10);
        assertThat(s.creditBandLow()).isEqualTo(1.00);
        assertThat(s.creditBandHigh()).isEqualTo(1.20);
    }

    @Test
    void creditWithAnExplicitShortDeltaIsRejectedWhateverItsValue() {
        assertThat(errors("{'points':{}," + CREDIT + ",'shortDelta':0.1}"))
                .anyMatch(e -> e.startsWith("settings.shortDelta:") && e.contains("CREDIT"));
        assertThat(errors("{'points':{}," + CREDIT + ",'shortDelta':0.3}"))
                .anyMatch(e -> e.startsWith("settings.shortDelta:") && e.contains("CREDIT"));
    }

    @Test
    void creditParametersAreRequiredAndValidated() {
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT'}")).hasSize(3)
                .allMatch(e -> e.contains("required with strikeSelection CREDIT"));
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':'x','creditBandLow':1,'creditBandHigh':1.2}"))
                .anyMatch(e -> e.startsWith("settings.targetCredit: must be a finite number"));
        // low <= target <= high < width and low > 0
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.1,'creditBandLow':1.15,'creditBandHigh':1.2}"))
                .anyMatch(e -> e.contains("0 < low <= target <= high < width"));
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.1,'creditBandLow':1,'creditBandHigh':1.05}"))
                .anyMatch(e -> e.contains("0 < low <= target <= high < width"));
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.1,'creditBandLow':0,'creditBandHigh':1.2}"))
                .anyMatch(e -> e.contains("0 < low <= target <= high < width"));
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.1,'creditBandLow':1,'creditBandHigh':10}"))
                .anyMatch(e -> e.contains("0 < low <= target <= high < width"));
        // boundaries equal to the target are allowed
        assertThat(errors("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.1,'creditBandLow':1.1,'creditBandHigh':1.1}"))
                .isEmpty();
    }

    @Test
    void unknownModesAndStrayCreditKeysAreRejected() {
        assertThat(errors("{'points':{},'strikeSelection':'CREDITS'}")).anyMatch(e -> e.startsWith("settings.strikeSelection:"));
        assertThat(errors("{'points':{},'strikeSelection':1}")).anyMatch(e -> e.startsWith("settings.strikeSelection:"));
        assertThat(errors("{'points':{},'exitTriggerBasis':'DEBIT'}")).anyMatch(e -> e.startsWith("settings.exitTriggerBasis:"));
        assertThat(errors("{'points':{},'targetCredit':1.1}")).anyMatch(e -> e.contains("only allowed with strikeSelection CREDIT"));
        assertThat(errors("{'points':{},'strikeSelection':'DELTA','creditBandLow':1}"))
                .anyMatch(e -> e.contains("only allowed with strikeSelection CREDIT"));
        assertThat(errors("{'points':{},'exitTriggerBasis':'ADJUSTED_DEBIT','stopTrigger':'STRIKE_TOUCH'}"))
                .anyMatch(e -> e.contains("cannot be combined"));
    }

    // ---- the 12 candidate configurations ----

    @Test
    void theTwelveCandidateConfigurationsDifferFromV25OnlyAsFrozen() throws Exception {
        Set<String> allowedAdded = Set.of("strikeSelection", "targetCredit", "creditBandLow", "creditBandHigh");
        for (String cell : CELLS) {
            ObjectNode v25 = tree(DIR.resolve("experiments/E022/v25-" + cell + ".json"));
            for (int version : new int[] {26, 27, 28}) {
                Path file = DIR.resolve("experiments/E023/v" + version + "-" + cell + ".json");
                assertThat(Files.exists(file)).as(file.toString()).isTrue();
                ObjectNode c = tree(file);
                assertThat(c.get("version").intValue()).isEqualTo(version);
                assertThat(c.get("rules")).isEqualTo(v25.get("rules"));
                assertThat(c.get("strategyClass")).isEqualTo(v25.get("strategyClass"));
                assertThat(c.get("dataset")).isEqualTo(v25.get("dataset"));
                assertThat(c.get("id")).isEqualTo(v25.get("id"));
                JsonNode cs = c.get("settings");
                JsonNode vs = v25.get("settings");
                assertThat(OdteSettings.errors(cs)).as(file.toString()).isEmpty();
                assertThat(cs.has("shortDelta")).isFalse();
                assertThat(cs.get("priceScenario")).isEqualTo(vs.get("priceScenario"));
                Set<String> expectedDiffs = new TreeSet<>(allowedAdded);
                expectedDiffs.add("shortDelta");
                if (version >= 27) {
                    expectedDiffs.add("entryEnd");
                }
                if (version == 28) {
                    expectedDiffs.addAll(Set.of("takeProfitFraction", "exitTriggerBasis"));
                }
                Set<String> actual = new TreeSet<>();
                Iterator<String> names = cs.fieldNames();
                while (names.hasNext()) {
                    String k = names.next();
                    if (!cs.get(k).equals(vs.get(k))) {
                        actual.add(k);
                    }
                }
                vs.fieldNames().forEachRemaining(k -> {
                    if (!cs.has(k)) {
                        actual.add(k);
                    }
                });
                assertThat(actual).as(file.toString()).isEqualTo(expectedDiffs);
                OdteSettings s = OdteSettings.parse(cs);
                assertThat(s.strikeSelection()).isEqualTo(StrikeSelection.CREDIT);
                assertThat(s.commission()).isZero();
                assertThat(s.slippage()).isEqualTo(0.05);
                assertThat(s.stopLossMultiple()).isEqualTo(2.0);
                assertThat(s.exitBy().toString()).isEqualTo("15:45");
                assertThat(s.entryEnd().toString()).isEqualTo(version == 26 ? "15:00" : "12:00");
                assertThat(s.takeProfitFraction()).isEqualTo(version == 28 ? 0.30 : 0.25);
                assertThat(s.exitTriggerBasis()).isEqualTo(version == 28 ? ExitTriggerBasis.ADJUSTED_DEBIT : ExitTriggerBasis.MARK);
            }
        }
    }
}
