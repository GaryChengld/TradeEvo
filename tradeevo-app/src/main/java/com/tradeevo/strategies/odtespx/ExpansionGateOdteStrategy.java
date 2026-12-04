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
 * M009 / E019: v3 with a per-day volatility-expansion gate on its final OPEN. Design:
 * {@code strategies/odte-spx-credit-spread/research/M009-market-behaviour-thesis.md}.
 * <p>
 * Everything is v3's (scores, data validity, strikes, pricing, exits, output) plus one rule with the action
 * {@link ExpansionGatePolicy#ACTION}. When that rule is TRUE at a step where v3 opens, the entry is cancelled and the
 * day takes no further entry ({@link ExpansionGate}). Entry confirmation (E009) is not supported.
 * <p>
 * Known real-time limit: {@code rangeEm} is M008's fact, unchanged, and exists only on the 5-minute grid. At an
 * off-grid real-time {@code asOf} (10:02, say) the E019 and A1 gate rules cannot be TRUE, so the gate acts there only
 * through the earlier grid steps the real-time call replays. Backtests and the M009 count run on the grid only and
 * are not affected.
 */
@Component
public class ExpansionGateOdteStrategy extends OdteSpxCreditSpreadStrategy {

    static final List<String> GATE_ACTIONS = actions();

    public ExpansionGateOdteStrategy(SpreadPricers pricers) {
        super(pricers);
    }

    private static List<String> actions() {
        List<String> a = new ArrayList<>(ACTIONS);
        a.add(ExpansionGatePolicy.ACTION);
        return List.copyOf(a);
    }

    @Override
    public String description() {
        return "SPX 0DTE call/put credit spreads scored every 5 minutes, with a volatility-expansion gate that cancels "
                + "the day's entry. Data: one ODTE-SPX daily JSON file (market_data, market_summary, positions).";
    }

    @Override
    protected List<String> allowedActions() {
        return GATE_ACTIONS;
    }

    @Override
    EntryPolicy entryPolicy(RuleSet rules, OdteSettings settings) {
        return new ExpansionGatePolicy(rules, settings);
    }

    @Override
    OpenFilter openFilter(RuleSet rules) {
        return rules.all().stream().filter(r -> ExpansionGatePolicy.ACTION.equals(r.action())).findFirst()
                .map(r -> (OpenFilter) new ExpansionGate(r.name())).orElse(null);
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        List<String> errors = new ArrayList<>(super.validate(config));
        long n = config.rules().stream().map(RuleConfig::action).filter(ExpansionGatePolicy.ACTION::equals).count();
        if (n != 1) {
            errors.add("rules: exactly one " + ExpansionGatePolicy.ACTION + " rule is required, found " + n);
        }
        JsonNode settings = config.settingsOrEmpty();
        if (OdteSettings.errors(settings).isEmpty() && OdteSettings.parse(settings).entryConfirmationSteps() != 1) {
            errors.add("settings.entryConfirmationSteps: must be 1 with the expansion gate");
        }
        return errors;
    }
}
