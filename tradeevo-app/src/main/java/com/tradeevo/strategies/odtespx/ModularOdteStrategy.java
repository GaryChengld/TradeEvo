package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Component;

import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/**
 * M008 / E018: SPX 0DTE credit spreads whose entry decision is four modules: Market State, Direction Selection, Risk
 * Assessment and Entry Timing. Design: {@code strategies/odte-spx-credit-spread/research/M008-strategy-architecture.md}.
 * <p>
 * Everything else is v3's: data validity, strikes, pricing, exits and output. The modules are core rules with the
 * actions in {@link ModularEntryPolicy#ACTIONS}. A config needs exactly one DIRECTION_PUT and one DIRECTION_CALL rule,
 * and at most one rule for each block action. The ablation arms remove a block rule or change the direction rules.
 */
@Component
public class ModularOdteStrategy extends OdteSpxCreditSpreadStrategy {

    public ModularOdteStrategy(SpreadPricers pricers) {
        super(pricers);
    }

    @Override
    public String description() {
        return "SPX 0DTE call/put credit spreads with a four-module entry (market state, direction, risk, timing), "
                + "evaluated every 5 minutes. Data: one ODTE-SPX daily JSON file (market_data, market_summary, positions).";
    }

    @Override
    protected List<String> allowedActions() {
        return ModularEntryPolicy.ACTIONS;
    }

    @Override
    EntryPolicy entryPolicy(RuleSet rules, OdteSettings settings) {
        return new ModularEntryPolicy(rules);
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        List<String> errors = new ArrayList<>(super.validate(config));
        for (String action : ModularEntryPolicy.ACTIONS) {
            long n = config.rules().stream().map(RuleConfig::action).filter(action::equals).count();
            boolean direction = ModularEntryPolicy.DIRECTION_PUT.equals(action)
                    || ModularEntryPolicy.DIRECTION_CALL.equals(action);
            if (direction && n != 1) {
                errors.add("rules: exactly one " + action + " rule is required, found " + n);
            } else if (!direction && n > 1) {
                errors.add("rules: at most one " + action + " rule is allowed, found " + n);
            }
        }
        return errors;
    }
}
