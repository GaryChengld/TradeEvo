package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.defaults;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.odtespx.DayData.Candle;

/** M004 / E016: momentum facts looked up from the decision time T with exact labels, no fallback. */
class MomentumFactsTest {

    static final List<String> MOM = List.of("spxMom10mEm", "spxMomPrev10mEm", "spxMomChange10mEm", "spxMom20mEm");

    private static MarketView view(ObjectNode day, String at) {
        return MarketView.at(parse(day), t(at), defaults(), LocalTime.of(16, 0));
    }

    /** No 09:30 bar; closes 09:35 6000, 09:40 6001, 09:45 6010, 09:50 6012, 09:55 6005 unless replaced. */
    private static ObjectNode morning(String skip, String replaceLabel, String withLabel, boolean invalid) {
        ObjectNode day = day();
        String[][] bars = {{"09:35", "6000"}, {"09:40", "6001"}, {"09:45", "6010"}, {"09:50", "6012"}, {"09:55", "6005"}};
        for (String[] b : bars) {
            if (b[0].equals(skip)) {
                continue;
            }
            String label = b[0].equals(replaceLabel) ? withLabel : b[0];
            double c = Double.parseDouble(b[1]);
            if (invalid && b[0].equals(replaceLabel)) {
                candle(day, label, c, c - 1, c + 1, c, c); // high below low
            } else {
                candle(day, label, c, c + 1, c - 1, c, c);
            }
        }
        flatPoints(day, "09:30", "10:00", 20, 500);
        return day;
    }

    @Test
    void availableAtTenWithoutA0930BarFromTheExactEndpoints() {
        MarketView v = view(morning(null, null, null, false), "10:00");
        double em = (Double) v.facts().get("emDay");
        assertThat(em).isPositive();
        assertThat((Double) v.facts().get("spxMom10mEm")).isCloseTo((6005 - 6010) / em, within(1e-12));
        assertThat((Double) v.facts().get("spxMomPrev10mEm")).isCloseTo((6010 - 6000) / em, within(1e-12));
        assertThat((Double) v.facts().get("spxMomChange10mEm"))
                .isCloseTo((6005 - 6010) / em - (6010 - 6000) / em, within(1e-12));
        // M005 / E017: from the two outer endpoints directly
        assertThat((Double) v.facts().get("spxMom20mEm")).isEqualTo((6005.0 - 6000.0) / em);
    }

    @Test
    void aMissingMiddleEndpointRemovesAllFourEvenWithBothOuterEndpoints() {
        MarketView v = view(morning("09:45", null, null, false), "10:00");
        assertThat(v.facts()).doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void aMissingEndpointRemovesAllThree() {
        assertThat(view(morning("09:45", null, null, false), "10:00").facts()).doesNotContainKeys(MOM.toArray(String[]::new));
        assertThat(view(morning("09:35", null, null, false), "10:00").facts()).doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void noFallbackWhenTMinus5IsMissingAndSpxIsStillValid() {
        MarketView v = view(morning("09:55", null, null, false), "10:00");
        assertThat(v.facts()).containsKey("spx"); // the engine still has a VALID SPX from 09:50
        assertThat(v.facts()).doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void aLabelWithSecondsDoesNotReplaceTheExactLabel() {
        MarketView v = view(morning(null, "09:45", "09:45:30", false), "10:00");
        assertThat(v.facts()).doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void anInvalidEndpointRemovesAllThree() {
        assertThat(view(morning(null, "09:45", "09:45", true), "10:00").facts())
                .doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void theLookupStartsFromTheDecisionTime() {
        // At 10:07 the exact labels are 10:02, 09:52 and 09:42: none exists, so no fact, although 09:55 is the last bar.
        assertThat(view(morning(null, null, null, false), "10:07").facts()).doesNotContainKeys(MOM.toArray(String[]::new));
    }

    @Test
    void anInvalidEmDayRemovesAllThree() {
        List<Candle> cs = List.of(new Candle(LocalTime.of(9, 35), 1, 2, 1, 1, 1),
                new Candle(LocalTime.of(9, 45), 1, 2, 1, 2, 1), new Candle(LocalTime.of(9, 55), 1, 3, 1, 3, 1));
        assertThat(DiagnosticFacts.momentum(cs, LocalTime.of(10, 0), 50.0)).containsOnlyKeys(MOM);
        for (Double em : new Double[] {null, 0.0, -1.0, Double.NaN, Double.POSITIVE_INFINITY}) {
            assertThat(DiagnosticFacts.momentum(cs, LocalTime.of(10, 0), em)).as(String.valueOf(em)).isEmpty();
        }
    }
}
