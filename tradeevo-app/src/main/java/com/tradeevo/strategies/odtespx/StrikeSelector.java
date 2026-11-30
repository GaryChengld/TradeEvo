package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;
import java.util.Optional;

import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/** Picks the short strike by delta and prices the spread (design §8.1). */
final class StrikeSelector {

    /** How many grid steps out of the money the search may go. */
    static final int MAX_STEPS = 200;

    /**
     * A spread to sell.
     *
     * @param shortDelta model delta of the short leg (signed: negative for a put)
     * @param price      model value of the spread, before slippage
     */
    record Candidate(SpreadDirection direction, double shortStrike, double longStrike, double shortDelta, double price) {
    }

    private final OdteSettings settings;
    private final SpreadPricer pricer;
    private final OptionDeltas deltas;

    StrikeSelector(OdteSettings settings, SpreadPricer pricer, OptionDeltas deltas) {
        this.settings = settings;
        this.pricer = pricer;
        this.deltas = deltas;
    }

    /**
     * The first strike, walking out of the money from one grid step beyond spot, whose |delta| is at most
     * {@code shortDelta}; the long leg is {@code width} further out. Empty if none is found within {@link #MAX_STEPS}
     * steps or the spread price is not a number in {@code [0, width]}.
     */
    Optional<Candidate> select(SpreadDirection direction, double spx, double vix, LocalTime t) {
        double step = settings.strikeStep();
        boolean call = direction == SpreadDirection.BEAR_CALL;
        double first = call ? Math.floor(spx / step) * step + step : Math.ceil(spx / step) * step - step;
        for (int i = 0; i < MAX_STEPS; i++) {
            double strike = call ? first + i * step : first - i * step;
            if (strike <= 0) {
                return Optional.empty();
            }
            double delta = deltas.delta(spx, strike, vix, t, direction.optionType());
            if (Double.isFinite(delta) && Math.abs(delta) <= settings.shortDelta()) {
                double longStrike = call ? strike + settings.width() : strike - settings.width();
                if (longStrike <= 0) {
                    return Optional.empty();
                }
                double price = pricer.price(spx, vix, t, direction, strike, longStrike);
                if (!Double.isFinite(price) || price < 0 || price > settings.width()) {
                    return Optional.empty();
                }
                return Optional.of(new Candidate(direction, strike, longStrike, delta, price));
            }
        }
        return Optional.empty();
    }
}
