package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.DATE;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.pricing.SpreadDirection;

class FactCoverageTest {

    private static final Map<String, Long> NO_LOOKBACK = Map.of();
    private static final Set<String> NONE = Set.of();

    private static Trade trade(Horizon h) {
        return new Trade(DATE, SpreadDirection.BEAR_CALL, 6080, 6090, t("10:00"), 1.0, 0.95, t("10:30"), 0.5, "TIME",
                10.0, 6, 0, Map.of(), 0.1, 6000, 20, Map.of(), true, 10, 20, false, 1.0, 0.5, 0, 0.0, h, Map.of());
    }

    private static Horizon horizon(boolean complete, Boolean breached, Boolean closeOtm) {
        return new Horizon(10, 10, complete, breached, null, null, null, null, null, null, null, null, null, null,
                null, null, closeOtm);
    }

    @Test
    void zeroDenominatorGivesNullCoverage() {
        JsonNode j = new FactCoverage().toJson();
        JsonNode f = j.at("/facts/vixChange15mPct");
        assertThat(f.at("/entryWindow/total").asInt()).isZero();
        assertThat(f.at("/entryWindow/coverage").isNull()).isTrue();
        assertThat(f.at("/eligibleEntry/coverage").isNull()).isTrue();
        assertThat(f.at("/actualEntry/coverage").isNull()).isTrue();
        assertThat(j.at("/trades/total").asInt()).isZero();
    }

    @Test
    void missingFactsLowerCoverageInEveryScope() {
        FactCoverage c = new FactCoverage();
        c.step(Map.of("addChange15m", 1.0), Map.of("addChange15m", 15L), NONE, true, true);
        c.step(Map.of(), NO_LOOKBACK, NONE, true, true);
        c.step(Map.of("addChange15m", 2.0), Map.of("addChange15m", 15L), NONE, false, false);
        c.step(Map.of(), NO_LOOKBACK, NONE, false, false);
        JsonNode f = c.toJson().at("/facts/addChange15m");
        assertThat(f.at("/entryWindow/available").asInt()).isEqualTo(2);
        assertThat(f.at("/entryWindow/total").asInt()).isEqualTo(4);
        assertThat(f.at("/entryWindow/coverage").asDouble()).isEqualTo(0.5);
        assertThat(f.at("/eligibleEntry/available").asInt()).isEqualTo(1);
        assertThat(f.at("/eligibleEntry/total").asInt()).isEqualTo(2);
        assertThat(f.at("/actualEntry/available").asInt()).isEqualTo(1);
        assertThat(f.at("/actualEntry/total").asInt()).isEqualTo(2);
        assertThat(f.at("/actualEntry/coverage").asDouble()).isEqualTo(0.5);
    }

    @Test
    void actualEntryTotalEqualsTheTradeCount() {
        FactCoverage c = new FactCoverage();
        c.step(Map.of(), NO_LOOKBACK, NONE, true, true);
        c.step(Map.of(), NO_LOOKBACK, NONE, true, false);
        c.step(Map.of(), NO_LOOKBACK, NONE, false, true);
        c.trade(trade(horizon(true, false, true)));
        c.trade(trade(horizon(true, false, true)));
        JsonNode j = c.toJson();
        for (String name : DiagnosticFacts.NAMES) {
            assertThat(j.at("/facts/" + name + "/actualEntry/total").asInt()).isEqualTo(2);
        }
        assertThat(j.at("/trades/total").asInt()).isEqualTo(2);
    }

    @Test
    void lookbackCountsSplitExactFromExtended() {
        FactCoverage c = new FactCoverage();
        c.step(Map.of("vixChange15mPct", 1.0, "vixChange30mPct", 1.0), Map.of("vixChange15mPct", 15L,
                "vixChange30mPct", 30L), NONE, false, false);
        c.step(Map.of("vixChange15mPct", 1.0, "vixChange30mPct", 1.0), Map.of("vixChange15mPct", 20L,
                "vixChange30mPct", 33L), NONE, false, false);
        c.step(Map.of(), NO_LOOKBACK, NONE, false, false);
        JsonNode j = c.toJson();
        assertThat(j.at("/facts/vixChange15mPct/lookbackExact").asInt()).isEqualTo(1);
        assertThat(j.at("/facts/vixChange15mPct/lookbackExtended").asInt()).isEqualTo(1);
        assertThat(j.at("/facts/vixChange30mPct/lookbackExact").asInt()).isEqualTo(1);
        assertThat(j.at("/facts/vixChange30mPct/lookbackExtended").asInt()).isEqualTo(1);
        assertThat(j.at("/facts/realizedVol30m").has("lookbackExact")).isFalse();
        assertThat(j.at("/facts/realizedVol30m").has("notYetAvailable")).isTrue();
        assertThat(j.at("/facts/vixChange15mPct").has("notYetAvailable")).isFalse();
    }

    @Test
    void notYetAvailableIsCountedSeparatelyFromDataGaps() {
        FactCoverage c = new FactCoverage();
        c.step(Map.of(), NO_LOOKBACK, Set.of("trendEfficiency30m"), false, false);
        c.step(Map.of(), NO_LOOKBACK, NONE, false, false);
        JsonNode f = c.toJson().at("/facts/trendEfficiency30m");
        assertThat(f.get("notYetAvailable").asInt()).isEqualTo(1);
        assertThat(f.at("/entryWindow/available").asInt()).isZero();
        assertThat(f.at("/entryWindow/total").asInt()).isEqualTo(2);
    }

    @Test
    void tradeCountsSplitBreachedTrueFalseUnknown() {
        FactCoverage c = new FactCoverage();
        c.trade(trade(horizon(true, true, true)));
        c.trade(trade(horizon(true, false, false)));
        c.trade(trade(horizon(false, null, null)));
        c.trade(trade(null));
        JsonNode t = c.toJson().get("trades");
        assertThat(t.get("total").asInt()).isEqualTo(4);
        assertThat(t.get("horizonComplete").asInt()).isEqualTo(2);
        assertThat(t.at("/horizonBreached/true").asInt()).isEqualTo(1);
        assertThat(t.at("/horizonBreached/false").asInt()).isEqualTo(1);
        assertThat(t.at("/horizonBreached/unknown").asInt()).isEqualTo(2);
        assertThat(t.get("closeOtmAvailable").asInt()).isEqualTo(2);
    }
}
