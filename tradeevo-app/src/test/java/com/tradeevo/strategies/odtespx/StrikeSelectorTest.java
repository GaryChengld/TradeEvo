package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.defaults;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;

import org.junit.jupiter.api.Test;

import com.tradeevo.AppTestSupport;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricers;

class StrikeSelectorTest {

    static final ResolvedPricer SHIPPED = new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER).create(null);
    static final OptionDeltas DELTAS = (OptionDeltas) SHIPPED.pricer();
    private static final StrikeSelector SELECTOR = new StrikeSelector(defaults(), SHIPPED.pricer(), DELTAS);
    private static final LocalTime AT = t("11:30");

    @Test
    void callShortIsTheFirstStrikeAtOrBelowTargetDelta() {
        StrikeSelector.Candidate c = SELECTOR.select(SpreadDirection.BEAR_CALL, 6001, 20, AT).orElseThrow();
        assertThat(c.shortStrike() % 5).isZero();
        assertThat(c.shortStrike()).isGreaterThan(6001);
        assertThat(Math.abs(DELTAS.delta(6001, c.shortStrike(), 20, AT, OptionType.CALL))).isLessThanOrEqualTo(0.10);
        assertThat(Math.abs(DELTAS.delta(6001, c.shortStrike() - 5, 20, AT, OptionType.CALL))).isGreaterThan(0.10);
        assertThat(c.longStrike()).isEqualTo(c.shortStrike() + 10);
        assertThat(c.shortDelta()).isEqualTo(DELTAS.delta(6001, c.shortStrike(), 20, AT, OptionType.CALL));
        assertThat(c.price()).isEqualTo(SHIPPED.pricer().price(6001, 20, AT, SpreadDirection.BEAR_CALL,
                c.shortStrike(), c.longStrike()));
    }

    @Test
    void putShortIsTheFirstStrikeAtOrBelowTargetDelta() {
        StrikeSelector.Candidate c = SELECTOR.select(SpreadDirection.BULL_PUT, 5999, 20, AT).orElseThrow();
        assertThat(c.shortStrike()).isLessThan(5999);
        assertThat(Math.abs(DELTAS.delta(5999, c.shortStrike(), 20, AT, OptionType.PUT))).isLessThanOrEqualTo(0.10);
        assertThat(Math.abs(DELTAS.delta(5999, c.shortStrike() + 5, 20, AT, OptionType.PUT))).isGreaterThan(0.10);
        assertThat(c.longStrike()).isEqualTo(c.shortStrike() - 10);
    }

    @Test
    void firstCandidateIsOneStepOutOfTheMoneyEvenOnAGridPrice() {
        StrikeSelector wide = new StrikeSelector(OdteFixtures.settings("{'points':{},'shortDelta':0.49}"),
                SHIPPED.pricer(), DELTAS);
        assertThat(wide.select(SpreadDirection.BEAR_CALL, 6000, 20, AT).orElseThrow().shortStrike()).isEqualTo(6005);
        assertThat(wide.select(SpreadDirection.BULL_PUT, 6000, 20, AT).orElseThrow().shortStrike()).isEqualTo(5995);
    }

    @Test
    void emptyWhenNoStrikeWithin200Steps() {
        assertThat(SELECTOR.select(SpreadDirection.BEAR_CALL, 6000, 2000, AT)).isEmpty();
    }

    @Test
    void emptyWhenThePriceIsInvalid() {
        StrikeSelector broken = new StrikeSelector(defaults(), (spx, vix, now, d, s, l) -> Double.NaN, DELTAS);
        assertThat(broken.select(SpreadDirection.BEAR_CALL, 6000, 20, AT)).isEmpty();
    }
}
