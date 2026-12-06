package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.UnknownPolicy;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;
import com.tradeevo.pricing.SpreadPricers;

/**
 * E008 research class (not a strategy version): v3 with the ADD rule results replaced as {@code settings.addOverride}
 * says ({@link AddOverride}, {@link AddOverridePolicy}). Design:
 * {@code strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md}.
 *
 * <p>Everything else is v3's: data validity (including the valid-ADD entry gate), scores of every other rule, strikes,
 * pricing, exits and output. Backtest only. The run's details gain {@code addOverride} (mode, arm, seed, and the
 * applied-direction log digest and counts) and its assumptions gain the override's identity.
 */
@Component
public class AddOverrideOdteStrategy extends OdteSpxCreditSpreadStrategy {

    static final String SETTING = "addOverride";

    public AddOverrideOdteStrategy(SpreadPricers pricers) {
        super(pricers);
    }

    @Override
    public String description() {
        return "E008 research class: SPX 0DTE credit spreads as version 3, with only the ADD rule results replaced "
                + "(REAL, NONE, or a seeded random or shuffled direction). Backtest only.";
    }

    private static JsonNode withoutOverride(JsonNode settings) {
        ObjectNode copy = settings.isObject() ? ((ObjectNode) settings).deepCopy()
                : com.fasterxml.jackson.databind.node.JsonNodeFactory.instance.objectNode();
        copy.remove(SETTING);
        return copy;
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        JsonNode settings = config.settingsOrEmpty();
        StrategyConfig v3 = new StrategyConfig(config.id(), config.version(), config.description(),
                config.strategyClass(), config.dataset(), withoutOverride(settings), config.rules());
        List<String> errors = new ArrayList<>(super.validate(v3));
        JsonNode rest = withoutOverride(settings);
        int steps = OdteSettings.errors(rest).isEmpty() ? AddOverrideLog.steps(OdteSettings.parse(rest)) : -1;
        List<String> own = AddOverride.errors(settings.get(SETTING), steps);
        errors.addAll(own);
        if (own.isEmpty()) {
            AddOverride o = AddOverride.parse(settings.get(SETTING));
            ruleErrors(config, o.callRule(), SCORE_CALL, errors);
            ruleErrors(config, o.putRule(), SCORE_PUT, errors);
        }
        if (OdteSettings.errors(rest).isEmpty() && OdteSettings.parse(rest).entryConfirmationSteps() != 1) {
            errors.add("settings.entryConfirmationSteps: must be 1 with the ADD override");
        }
        return errors;
    }

    private static void ruleErrors(StrategyConfig config, String name, String action, List<String> errors) {
        RuleConfig rule = config.rules().stream().filter(r -> r != null && name.equals(r.name())).findFirst()
                .orElse(null);
        if (rule == null) {
            errors.add("settings.addOverride: no rule named '" + name + "'");
            return;
        }
        if (!action.equals(rule.action())) {
            errors.add("settings.addOverride: rule '" + name + "' must have action " + action);
        }
        if (rule.effectiveOnUnknown() != UnknownPolicy.NO_MATCH) {
            errors.add("settings.addOverride: rule '" + name + "' must have onUnknown NO_MATCH");
        }
    }

    @Override
    public StrategyResult run(StrategyRunContext context) {
        if (context.mode() != RunMode.BACKTEST) {
            throw new IllegalArgumentException("settings.addOverride: backtest only");
        }
        return super.run(context);
    }

    @Override
    EntryPolicy entryPolicy(StrategyRunContext context, OdteSettings s, LocalTime close) {
        AddOverride o = AddOverride.parse(context.settings().get(SETTING));
        Map<LocalDate, String> donorCodes = o.donors() == null ? Map.of() : donorCodes(context, s, close, o);
        return new AddOverridePolicy(context.rules(), s, o, donorCodes, new AddOverrideLog(s));
    }

    /** Each valid day's real ADD codes per window step, from the run's own data; every donor must be a valid day. */
    private static Map<LocalDate, String> donorCodes(StrategyRunContext context, OdteSettings s, LocalTime close,
            AddOverride o) {
        Map<LocalDate, DayData> valid = new HashMap<>();
        for (DataFile file : context.data()) {
            DayData day = DayData.parse(file.date(), file.content(), s.vixLimits(), false);
            if (day.dataError() == null && file.date() != null) {
                valid.put(file.date(), day);
            }
        }
        AddOverrideLog grid = new AddOverrideLog(s);
        Map<LocalDate, String> codes = new HashMap<>();
        for (LocalDate donor : new TreeSet<>(o.donors().values())) {
            DayData day = valid.get(donor);
            if (day == null) {
                throw new IllegalArgumentException("settings.addOverride: donor " + donor
                        + " is not a valid day of the run");
            }
            char[] c = new char[grid.steps()];
            for (int i = 0; i < c.length; i++) {
                LocalTime t = s.entryStart().plusMinutes((long) i * s.stepMinutes());
                c[i] = AddOverridePolicy.code(MarketView.at(day, t, s, close).add());
            }
            codes.put(donor, new String(c));
        }
        return codes;
    }

    @Override
    StrategyResult finish(EntryPolicy policy, StrategyResult result) {
        AddOverridePolicy p = (AddOverridePolicy) policy;
        Set<LocalDate> evaluated = p.log().dates();
        Set<LocalDate> drawn = p.override().calls() != null ? p.override().calls().keySet()
                : p.override().donors() != null ? p.override().donors().keySet() : evaluated;
        Set<LocalDate> extra = new TreeSet<>(drawn);
        extra.removeAll(evaluated);
        if (!extra.isEmpty()) {
            throw new IllegalArgumentException("settings.addOverride: draws for dates that are not valid days of the "
                    + "run: " + extra);
        }
        ObjectNode details = ((ObjectNode) result.details()).deepCopy();
        ObjectNode summary = identity(p.override());
        summary.setAll(p.log().toJson());
        details.set(SETTING, summary);
        ObjectNode assumptions = ((ObjectNode) result.assumptions()).deepCopy();
        assumptions.set(SETTING, identity(p.override()));
        return new StrategyResult(result.metrics(), details, result.warnings(), assumptions);
    }

    private static ObjectNode identity(AddOverride o) {
        ObjectNode n = com.fasterxml.jackson.databind.node.JsonNodeFactory.instance.objectNode();
        n.put("mode", o.mode().name()).put("callRule", o.callRule()).put("putRule", o.putRule());
        if (o.arm() != null) {
            n.put("arm", o.arm()).put("seedId", o.seedId());
        }
        return n;
    }
}
