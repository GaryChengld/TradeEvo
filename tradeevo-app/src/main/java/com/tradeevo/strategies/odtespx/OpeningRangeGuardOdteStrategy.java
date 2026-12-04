package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/**
 * M014 / E021: v3 with the opening-range midpoint guard on its final OPEN. Design:
 * {@code strategies/odte-spx-credit-spread/research/M014-opening-range-structure.md}.
 * <p>
 * Everything is v3's (scores, data validity, strikes, pricing, exits, output) plus one rule with the action
 * {@link OpeningRangeGuardPolicy#ACTION_CALL} and one with {@link OpeningRangeGuardPolicy#ACTION_PUT}. When v3 opens
 * the side whose rule is TRUE, the entry is cancelled and the day takes no further entry ({@link OpeningRangeGuard}).
 * Entry confirmation (E009) is not supported. The opening range is fixed from 10:00 and does not depend on the
 * 5-minute grid, so an off-grid real-time {@code asOf} sees the same range.
 */
@Component
public class OpeningRangeGuardOdteStrategy extends OdteSpxCreditSpreadStrategy {

    static final List<String> GUARD_ACTIONS = actions();

    public OpeningRangeGuardOdteStrategy(SpreadPricers pricers) {
        super(pricers);
    }

    private static List<String> actions() {
        List<String> a = new ArrayList<>(ACTIONS);
        a.add(OpeningRangeGuardPolicy.ACTION_CALL);
        a.add(OpeningRangeGuardPolicy.ACTION_PUT);
        return List.copyOf(a);
    }

    @Override
    public String description() {
        return "SPX 0DTE call/put credit spreads scored every 5 minutes, with an opening-range midpoint guard that "
                + "cancels the day's entry. Data: one ODTE-SPX daily JSON file (market_data, market_summary, "
                + "positions).";
    }

    @Override
    protected List<String> allowedActions() {
        return GUARD_ACTIONS;
    }

    @Override
    EntryPolicy entryPolicy(RuleSet rules, OdteSettings settings) {
        return new OpeningRangeGuardPolicy(rules, settings);
    }

    @Override
    OpenFilter openFilter(RuleSet rules) {
        String call = ruleName(rules, OpeningRangeGuardPolicy.ACTION_CALL);
        String put = ruleName(rules, OpeningRangeGuardPolicy.ACTION_PUT);
        return call == null && put == null ? null : new OpeningRangeGuard(call, put);
    }

    private static String ruleName(RuleSet rules, String action) {
        return rules.all().stream().filter(r -> action.equals(r.action())).map(RuleSet.NamedRule::name).findFirst()
                .orElse(null);
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        List<String> errors = new ArrayList<>(super.validate(config));
        for (String action : List.of(OpeningRangeGuardPolicy.ACTION_CALL, OpeningRangeGuardPolicy.ACTION_PUT)) {
            long n = config.rules().stream().map(RuleConfig::action).filter(action::equals).count();
            if (n != 1) {
                errors.add("rules: exactly one " + action + " rule is required, found " + n);
            }
        }
        JsonNode settings = config.settingsOrEmpty();
        if (OdteSettings.errors(settings).isEmpty() && OdteSettings.parse(settings).entryConfirmationSteps() != 1) {
            errors.add("settings.entryConfirmationSteps: must be 1 with the opening-range guard");
        }
        return errors;
    }
}
