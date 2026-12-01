package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.Truth;
import com.tradeevo.core.rule.UnknownFactsException;
import com.tradeevo.core.rule.UnknownPolicy;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * The single decision function used by both the backtest and real-time evaluation (design §5.1):
 * {@code evaluate(market at T, trading state)}.
 */
final class Evaluator {

    private final RuleSet rules;
    private final OdteSettings s;
    private final StrikeSelector selector;
    private final SpreadPricer pricer;

    Evaluator(RuleSet rules, OdteSettings settings, StrikeSelector selector, SpreadPricer pricer) {
        this.rules = rules;
        this.s = settings;
        this.selector = selector;
        this.pricer = pricer;
    }

    private record Scores(int call, int put, Map<String, String> results, List<String> failedGates) {
    }

    Decision evaluate(MarketView view, TradingState state) {
        return evaluate(view, state, false);
    }

    /**
     * The step before the entry window (E009 9a first confirmation): the entry path with only the window-start check
     * relaxed. The caller must never open from it.
     */
    Decision evaluatePreWindow(MarketView view, TradingState state) {
        return evaluate(view, state, true);
    }

    private Decision evaluate(MarketView view, TradingState state, boolean beforeWindowAllowed) {
        Map<String, Object> facts = view.facts();
        Map<String, Candidate> candidates = new LinkedHashMap<>();
        if (view.spx().valid() && view.vix().valid()) {
            double spx = view.spx().value();
            double vix = view.vix().value();
            selector.select(SpreadDirection.BEAR_CALL, spx, vix, view.time()).ifPresent(c -> candidates.put("call", c));
            selector.select(SpreadDirection.BULL_PUT, spx, vix, view.time()).ifPresent(c -> candidates.put("put", c));
        }
        Candidate call = candidates.get("call");
        Candidate put = candidates.get("put");
        if (call != null) {
            facts.put("callShortStrike", call.shortStrike());
            facts.put("callCredit", call.price());
            if (view.callWall() != null) {
                facts.put("callShortAboveWall", call.shortStrike() >= view.callWall());
            }
        }
        if (put != null) {
            facts.put("putShortStrike", put.shortStrike());
            facts.put("putCredit", put.price());
            if (view.putWall() != null) {
                facts.put("putShortBelowWall", put.shortStrike() <= view.putWall());
            }
        }
        Scores scores = score(facts);
        Context ctx = new Context(view, scores, facts, candidates);
        if (state.position() != null) {
            return exit(ctx, state.position());
        }
        return entry(ctx, state, beforeWindowAllowed);
    }

    private record Context(MarketView view, Scores scores, Map<String, Object> facts,
            Map<String, Candidate> candidates) {

        Decision decision(String kind, SpreadDirection side, Candidate candidate, String reason, List<String> warnings,
                Double mark) {
            return new Decision(view.time(), kind, side, candidate, scores.call(), scores.put(), scores.results(), reason,
                    warnings, facts, view.qualityReport(), candidates, mark, null);
        }

        Decision noTrade(String reason) {
            return decision(Decision.NO_TRADE, null, null, reason, List.of(), null);
        }
    }

    private Decision entry(Context ctx, TradingState state, boolean beforeWindowAllowed) {
        MarketView view = ctx.view();
        if ((view.time().isBefore(s.entryStart()) && !beforeWindowAllowed) || view.time().isAfter(s.entryEnd())) {
            return ctx.noTrade("OUTSIDE_ENTRY_WINDOW");
        }
        if (state.entriesToday() >= s.maxEntriesPerDay()) {
            return ctx.noTrade("MAX_ENTRIES_REACHED");
        }
        if (view.day().dataError() != null) {
            return ctx.noTrade("DATA_ERROR: " + view.day().dataError());
        }
        if (!view.requiredForEntryValid()) {
            return ctx.noTrade("DATA_INSUFFICIENT: " + view.insufficient(true));
        }
        if (!ctx.scores().failedGates().isEmpty()) {
            return ctx.noTrade("GATE_FAILED: " + String.join(",", ctx.scores().failedGates()));
        }
        int callScore = ctx.scores().call();
        int putScore = ctx.scores().put();
        boolean callPasses = callScore >= s.scoreThreshold();
        boolean putPasses = putScore >= s.scoreThreshold();
        if (!callPasses && !putPasses) {
            return ctx.noTrade("BELOW_THRESHOLD");
        }
        if (callPasses && putPasses && callScore == putScore) {
            return ctx.noTrade("TIED_SCORES");
        }
        boolean callSide = callPasses && (!putPasses || callScore > putScore);
        Candidate candidate = ctx.candidates().get(callSide ? "call" : "put");
        if (candidate == null || candidate.price() - s.slippage() <= 0) {
            return ctx.noTrade("INVALID_PRICE");
        }
        List<String> warnings = new ArrayList<>();
        if (candidate.price() < s.minCredit()) {
            if (s.enforceMinCredit()) {
                return ctx.noTrade("MIN_CREDIT");
            }
            warnings.add(String.format(Locale.ROOT, "estimated credit %.2f is below minCredit %.2f", candidate.price(),
                    s.minCredit()));
        }
        return ctx.decision(Decision.OPEN, candidate.direction(), candidate, null, warnings, null);
    }

    /**
     * Exit checks for a held spread (design §8.3, §8.4). Without a usable price it holds and says why. In order: past
     * exitBy every exit is a time exit (the replay records it as TIME_LATE); then stop-loss, take-profit, the first
     * matching CLOSE rule, and exitBy.
     */
    private Decision exit(Context ctx, TradingState.Position p) {
        MarketView view = ctx.view();
        String closeRule = closeRule(ctx);
        if (!view.spx().valid() || !view.vix().valid()) {
            return ctx.decision(Decision.HOLD, p.direction(), null, "DATA_INSUFFICIENT: " + view.insufficient(false),
                    List.of(), null);
        }
        double mark;
        try {
            mark = pricer.price(view.spx().value(), view.vix().value(), view.time(), p.direction(), p.shortStrike(),
                    p.longStrike());
        } catch (IllegalArgumentException e) {
            mark = Double.NaN;
        }
        double width = Math.abs(p.longStrike() - p.shortStrike());
        if (!Double.isFinite(mark) || mark < 0 || mark > width) {
            return ctx.decision(Decision.HOLD, p.direction(), null, "INVALID_PRICE", List.of(), null);
        }
        if (s.priceScenario() != null) { // E004, backtest only: the model mark is only scaled after it is validated
            double intrinsic = p.direction().intrinsic(view.spx().value(), p.shortStrike(), p.longStrike());
            mark = s.priceScenario().mark(mark, intrinsic, width);
        }
        String reason = null;
        if (view.time().isAfter(s.exitBy())) {
            reason = "TIME";
        } else if (mark >= p.entryCredit() * s.stopLossMultiple()) {
            reason = "STOP_LOSS";
        } else if (mark <= p.entryCredit() * s.takeProfitFraction()) {
            reason = "TAKE_PROFIT";
        } else if (closeRule != null) {
            reason = "CLOSE_RULE: " + closeRule;
        } else if (!view.time().isBefore(s.exitBy())) {
            reason = "TIME";
        }
        return ctx.decision(reason != null ? Decision.CLOSE : Decision.HOLD, p.direction(), null, reason, List.of(),
                mark);
    }

    /**
     * Evaluates every CLOSE rule (recording each result) and returns the first that matches after its onUnknown
     * policy, or null.
     */
    private String closeRule(Context ctx) {
        Facts facts = Facts.of(ctx.facts());
        String first = null;
        for (RuleSet.NamedRule rule : rules.all()) {
            if (!OdteSpxCreditSpreadStrategy.CLOSE.equals(rule.action())) {
                continue;
            }
            Truth truth = rules.evaluate(rule.name(), facts);
            ctx.scores().results().put(rule.name(), truth.name());
            if (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.FAIL) {
                throw new UnknownFactsException("rule '" + rule.name() + "' is UNKNOWN (onUnknown=FAIL) at "
                        + ctx.facts().get("time"));
            }
            boolean matched = truth == Truth.TRUE || (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.MATCH);
            if (matched && first == null) {
                first = rule.name();
            }
        }
        return first;
    }

    private Scores score(Map<String, Object> factMap) {
        Facts facts = Facts.of(factMap);
        int call = 0;
        int put = 0;
        Map<String, String> results = new LinkedHashMap<>();
        List<String> failedGates = new ArrayList<>();
        for (RuleSet.NamedRule rule : rules.all()) {
            String action = rule.action();
            boolean gate = OdteSpxCreditSpreadStrategy.GATE.equals(action);
            if (!gate && !OdteSpxCreditSpreadStrategy.SCORE_ACTIONS.contains(action)) {
                continue;
            }
            Truth truth = rules.evaluate(rule.name(), facts);
            results.put(rule.name(), truth.name());
            if (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.FAIL) {
                throw new UnknownFactsException("rule '" + rule.name() + "' is UNKNOWN (onUnknown=FAIL) at "
                        + factMap.get("time"));
            }
            boolean matched = truth == Truth.TRUE || (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.MATCH);
            if (gate) {
                if (!matched) {
                    failedGates.add(rule.name());
                }
                continue;
            }
            int points = s.points().getOrDefault(rule.name(), 0);
            if (matched && !OdteSpxCreditSpreadStrategy.SCORE_PUT.equals(action)) {
                call += points;
            }
            if (matched && !OdteSpxCreditSpreadStrategy.SCORE_CALL.equals(action)) {
                put += points;
            }
        }
        return new Scores(call, put, results, failedGates);
    }
}
