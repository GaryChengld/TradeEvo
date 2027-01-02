package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.Strategy;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;
import com.tradeevo.market.SessionRuler;
import com.tradeevo.market.VixQualification;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalAtomicSimulator;
import com.tradeevo.strategies.spxv001.HistoricalModelValuation;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Bars;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;
import com.tradeevo.strategies.spxv002.V002Inputs.PriorSession;
import com.tradeevo.strategies.spxv002.V002Inputs.SessionContext;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;

/**
 * Backtests the frozen V002 r5 rules ({@link V002Session}) over daily RADARS files, with the conventions of the
 * historical runs: model leg prices on a simulated five-point strike grid, simulated fills, and settlement of a
 * position still open at the close against the final SPX close. The rules are fixed in code; a config only selects
 * the variant, fees, pricing and calendar exceptions.
 */
@Component
public class V002Strategy implements Strategy {

    /** The variants that can run on archived data; the forward variants need natively delivered readings. */
    static final List<Variant> VARIANTS = List.of(Variant.EP_H1, Variant.EP_H2, Variant.EP_H3, Variant.E0_H);
    private static final Set<String> SETTINGS = Set.of("variant", "feePerContractLeg", "pricing", "holidays",
            "earlyCloseDates");
    private static final BigDecimal DEFAULT_FEE = new BigDecimal("1.50");
    private static final BigDecimal STRIKE_STEP = BigDecimal.valueOf(5);
    /** Late enough for every fill report, the final bar and the settlement to have arrived. */
    private static final LocalTime HORIZON = LocalTime.of(16, 20);

    private final SpreadPricers pricers;

    public V002Strategy(SpreadPricers pricers) {
        this.pricers = pricers;
    }

    @Override
    public String description() {
        return "SPX 0DTE credit spreads, frozen V002 r5 rules (backtest only). Data: one ODTE-SPX daily JSON file "
                + "(market_data.spx.candles_5m, market_data.other_indexes_history).";
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        JsonNode settings = config.settingsOrEmpty();
        List<String> errors = new ArrayList<>();
        settings.fieldNames().forEachRemaining(name -> {
            if (!SETTINGS.contains(name)) {
                errors.add("settings." + name + ": unknown setting");
            }
        });
        if (!config.rules().isEmpty()) {
            errors.add("rules: must be empty, the V002 rules are fixed");
        }
        if (variant(settings) == null) {
            errors.add("settings.variant: must be one of " + VARIANTS);
        }
        JsonNode fee = settings.get("feePerContractLeg");
        if (fee != null && (!fee.isNumber() || fee.decimalValue().signum() < 0)) {
            errors.add("settings.feePerContractLeg: must be a number of dollars, 0 or more");
        }
        errors.addAll(pricers.validate(settings.get("pricing"), SpreadPricers.SETTINGS_PATH));
        for (String key : List.of("holidays", "earlyCloseDates")) {
            if (settings.has(key) && dates(settings, key) == null) {
                errors.add("settings." + key + ": must be an array of yyyy-MM-dd dates");
            }
        }
        return errors;
    }

    private static Variant variant(JsonNode settings) {
        String name = settings.path("variant").asText();
        return VARIANTS.stream().filter(v -> v.name().equals(name)).findFirst().orElse(null);
    }

    /** The dates under {@code key} (empty if absent), or null if malformed. */
    private static Set<LocalDate> dates(JsonNode settings, String key) {
        JsonNode node = settings.get(key);
        Set<LocalDate> out = new HashSet<>();
        if (node == null) {
            return out;
        }
        if (!node.isArray()) {
            return null;
        }
        for (JsonNode item : node) {
            try {
                out.add(LocalDate.parse(item.asText()));
            } catch (DateTimeParseException e) {
                return null;
            }
        }
        return out;
    }

    /** One day's inputs, ready to be delivered in visibility order. */
    private record Prepared(CalendarDay day, V001Session.History history,
            List<HistoricalObservations.AddRow> add, Series series, List<Snapshot> snapshots,
            List<BarCheck> finalBars, Execution.Settlement settlement, List<Input> inputs) {
    }

    private record Input(Instant available, Object value) {
    }

    @Override
    public StrategyResult run(StrategyRunContext context) {
        if (context.mode() != RunMode.BACKTEST) {
            throw new IllegalStateException("V002 supports backtests only");
        }
        JsonNode settings = context.settings();
        Variant variant = variant(settings);
        Set<LocalDate> holidays = dates(settings, "holidays");
        Set<LocalDate> earlyCloses = dates(settings, "earlyCloseDates");
        ResolvedPricer resolved = pricers.create(settings.get("pricing"));
        boolean observed = context.observer() != ExecutionObserver.NONE;
        HistoricalRunConfig config = runConfig(settings, resolved);

        ArrayNode trades = JsonNodeFactory.instance.arrayNode();
        ArrayNode sessions = JsonNodeFactory.instance.arrayNode();
        ArrayNode dataErrors = JsonNodeFactory.instance.arrayNode();
        double gross = 0;
        double net = 0;
        int unresolved = 0;
        int rejectedVix = 0;
        PriorSession prior = null;

        for (DataFile file : context.data()) {
            LocalDate date = file.date();
            if (prior != null && !isPreviousSession(prior.date(), date, holidays)) {
                prior = null;
            }
            if (earlyCloses.contains(date)) {
                sessions.addObject().put("date", date.toString()).put("outcome", "EARLY_CLOSE_NOT_TRADED");
                prior = null;
                continue;
            }
            Prepared prepared;
            try {
                prepared = prepare(file, config, observed);
            } catch (IllegalArgumentException e) {
                dataErrors.addObject().put("date", date.toString()).put("error", e.getMessage());
                prior = null;
                continue;
            }
            rejectedVix += (int) prepared.history().vix().stream().filter(v -> !v.usable()).count();

            Executed executed = execute(context, variant, prior, prepared, config);
            V002Session session = executed.session();

            V001Session.Closure closure = session.closure();
            V001Session.Position position = executed.position();
            boolean finished = session.state() == V001Session.State.CLOSED
                    || session.state() == V001Session.State.DONE_NO_TRADE;
            ObjectNode day = sessions.addObject().put("date", date.toString()).put("state", session.state().name());
            if (closure != null) {
                day.put("outcome", closure.reason().name());
            }
            var snapshots = session.snapshots();
            if (!snapshots.isEmpty() && snapshots.getLast().reason() != null) {
                day.put("lastReason", snapshots.getLast().reason());
            }
            if (!finished) {
                unresolved++;
            }
            boolean traded = position != null
                    || closure != null && closure.gross() != null && closure.gross().signum() != 0;
            if (traded) {
                ObjectNode trade = trade(date, session, position, closure);
                trades.add(trade);
                if (closure != null && closure.gross() != null) {
                    gross += closure.gross().doubleValue();
                }
                if (closure != null && closure.net() != null) {
                    net += closure.net().doubleValue();
                }
                context.observer().observe("trade", trade::deepCopy);
            }
            prior = new PriorSession(date, SessionInputs.CLOSE, false, prepared.finalBars(), Evidence.MODELED,
                    "previous data file");
        }

        Map<String, Number> metrics = new LinkedHashMap<>();
        metrics.put("sessions", sessions.size());
        metrics.put("trades", trades.size());
        metrics.put("grossPnlTotal", gross);
        metrics.put("netPnlTotal", net);
        metrics.put("unresolved", unresolved);
        metrics.put("daysWithDataErrors", dataErrors.size());
        metrics.put("vixRejections", rejectedVix);
        ObjectNode details = JsonNodeFactory.instance.objectNode();
        details.set("trades", trades);
        details.set("sessions", sessions);
        details.set("dataErrors", dataErrors);
        List<String> warnings = new ArrayList<>();
        if (!dataErrors.isEmpty()) {
            warnings.add(dataErrors.size() + " day(s) had unreadable data and were not traded");
        }
        if (unresolved > 0) {
            warnings.add(unresolved + " session(s) did not reach a final state; their P&L is not in the totals");
        }
        return new StrategyResult(metrics, details, warnings, assumptions(variant, config, resolved));
    }

    private static HistoricalRunConfig runConfig(JsonNode settings, ResolvedPricer resolved) {
        BigDecimal fee = settings.has("feePerContractLeg") ? settings.get("feePerContractLeg").decimalValue()
                : DEFAULT_FEE;
        var fees = new HistoricalRunConfig.Fees(fee.signum() == 0 ? HistoricalRunConfig.FeeKind.EXPLICIT_ZERO
                : HistoricalRunConfig.FeeKind.CONFIGURED, fee, "strategy settings (USD per filled contract-leg)");
        return HistoricalRunConfig.candidate(fees, HistoricalRunConfig.Model.from(resolved, "TradeEvo pricing file"));
    }

    private static boolean isPreviousSession(LocalDate previous, LocalDate date, Set<LocalDate> holidays) {
        for (LocalDate between = previous.plusDays(1); between.isBefore(date); between = between.plusDays(1)) {
            boolean weekend = between.getDayOfWeek() == DayOfWeek.SATURDAY
                    || between.getDayOfWeek() == DayOfWeek.SUNDAY;
            if (!weekend && !holidays.contains(between)) {
                return false;
            }
        }
        return previous.isBefore(date);
    }

    private static Prepared prepare(DataFile file, HistoricalRunConfig config, boolean observed) {
        CalendarDay day = new CalendarDay(file.date(), Day.NORMAL);
        var projection = HistoricalObservations.project(file.content(), day, Evidence.MODELED, observed);
        var history = qualifyVix(projection.history());
        Series series = new Series("SPXW:" + file.date() + ":PM", file.date());
        List<Listing> listings = simulatedListings(day, series, history);
        List<Snapshot> snapshots = HistoricalModelValuation.generate(day, series, config, history, listings).stream()
                .map(HistoricalModelValuation.Generation::snapshot).filter(s -> s != null).toList();
        Bars bars = new Bars(day, Timing.R4.barGrace());
        bars.advance(SessionInputs.CLOSE, day.at(SessionInputs.CLOSE).plus(Timing.R4.barGrace()), history.bars());
        BarCheck closing = bars.checks().getLast();
        Execution.Settlement settlement = closing.status() != BarStatus.VALID ? null
                : new Execution.Settlement(0, series, BigDecimal.valueOf(closing.firstDelivery().close()),
                        day.at(SessionInputs.CLOSE), closing.firstDelivery().available(),
                        Execution.SettlementSource.MODELED_PROXY);

        List<Input> inputs = new ArrayList<>();
        history.bars().forEach(b -> inputs.add(new Input(b.available(), b)));
        history.vix().forEach(v -> inputs.add(new Input(v.available(), v)));
        listings.forEach(l -> inputs.add(new Input(l.available(), l)));
        snapshots.forEach(s -> inputs.add(new Input(s.completed(), s)));
        if (settlement != null) {
            inputs.add(new Input(settlement.available(), settlement));
        }
        for (var row : HistoricalObservations.archiveObservations(day, projection.addRows(), null)) {
            if (row.modeledVisibility() != null) {
                inputs.add(new Input(row.modeledVisibility(), row));
            }
        }
        inputs.sort(Comparator.comparing(Input::available)); // stable: equal times keep the order above
        return new Prepared(day, history, projection.addRows(), series, snapshots, bars.checks(), settlement, inputs);
    }

    /** Marks implausible VIX points unusable, checking them in label order, so no rule or leg price uses them. */
    private static V001Session.History qualifyVix(V001Session.History history) {
        List<Vix> vix = new ArrayList<>(history.vix());
        vix.sort(Comparator.comparing(Vix::observed));
        var results = VixQualification.apply(vix.stream()
                .map(v -> Double.isFinite(v.value()) ? (Double) v.value() : null).toList(),
                VixQualification.Limits.DEFAULT);
        for (int i = 0; i < vix.size(); i++) {
            Vix point = vix.get(i);
            var check = results.get(i).check();
            vix.set(i, new Vix(point.value(), point.observed(), point.available(),
                    point.usable() && check != null && check.usable()));
        }
        return new V001Session.History(history.bars(), vix, history.listings(), history.snapshots());
    }

    /** Every five-point strike that could be selected or held, listed as of each step that has a price. */
    private static List<Listing> simulatedListings(CalendarDay day, Series series, V001Session.History history) {
        List<Listing> listings = new ArrayList<>();
        Bars bars = new Bars(day, Timing.R4.barGrace());
        for (LocalTime time = SessionInputs.OPEN.plusMinutes(5); time.isBefore(SessionInputs.CLOSE);
                time = time.plusMinutes(5)) {
            Instant nominal = day.at(time);
            Instant asOf = nominal.plus(Timing.R4.evaluationDelay());
            bars.advance(time, asOf, history.bars());
            BarCheck last = bars.checks().getLast();
            Vix vix = SessionInputs.vixAt(history.vix(), nominal.minus(Duration.ofMinutes(10)), asOf, asOf, false);
            if (last.status() != BarStatus.VALID || vix == null) {
                continue;
            }
            double spot = last.firstDelivery().close();
            double remaining = Duration.between(time, SessionInputs.CLOSE).toMinutes() / 5.0;
            double reach = SessionRuler.remainingFromAnnualPoints(2.5 * spot * vix.value() / 100, remaining)
                    + Valuations.WIDTH;
            long low = Math.max(1, BigDecimal.valueOf(spot - reach)
                    .divide(STRIKE_STEP, 0, RoundingMode.FLOOR).longValueExact());
            long high = BigDecimal.valueOf(spot + reach)
                    .divide(STRIKE_STEP, 0, RoundingMode.CEILING).longValueExact();
            Set<BigDecimal> strikes = new TreeSet<>();
            for (long k = low; k <= high; k++) {
                strikes.add(STRIKE_STEP.multiply(BigDecimal.valueOf(k)));
            }
            for (OptionType type : OptionType.values()) {
                listings.add(new Listing(series, type, strikes, asOf));
            }
        }
        return listings;
    }

    /** @param position the filled position, which the session forgets once it closes; null if none opened */
    private record Executed(V002Session session, V001Session.Position position) {
    }

    /** Runs one session: delivers inputs and simulated fill reports in time order. */
    private static Executed execute(StrategyRunContext context, Variant variant, PriorSession prior,
            Prepared prepared, HistoricalRunConfig config) {
        CalendarDay day = prepared.day();
        var simulator = new HistoricalAtomicSimulator(prepared.series(), day.at(SessionInputs.CLOSE), config,
                prepared.snapshots());
        var session = new V002Session(new SessionContext(day, SessionInputs.CLOSE, prior, "data file dates"), variant,
                Evidence.MODELED, null, prepared.add(), null, simulator, context.observer());
        Instant horizon = day.at(HORIZON);
        List<Input> inputs = prepared.inputs();
        int next = 0;
        long sequence = 0;
        V001Session.Position position = null;
        while (true) {
            Instant time = earlier(session.nextEventTime(), simulator.nextTime());
            if (next < inputs.size()) {
                time = earlier(time, inputs.get(next).available());
            }
            if (time == null || time.isAfter(horizon)) {
                break;
            }
            List<V002Session.Receipt> receipts = new ArrayList<>();
            while (next < inputs.size() && inputs.get(next).available().equals(time)) {
                Object value = inputs.get(next++).value();
                receipts.add(receipt(time, ++sequence, value));
            }
            for (Execution.Report report : simulator.advanceTo(time)) {
                receipts.add(receipt(time, ++sequence, report));
                for (var fill : report.fills()) {
                    receipts.add(receipt(time, ++sequence, new V002Session.FillFee(fill.id(),
                            config.fees().forFilledContracts(Math.abs(fill.quantity())), time, Evidence.MODELED)));
                }
            }
            session.advanceTo(time, receipts);
            if (session.position() != null) {
                position = session.position();
            }
        }
        session.advanceTo(horizon, List.of());
        return new Executed(session, position);
    }

    private static V002Session.Receipt receipt(Instant time, long sequence, Object value) {
        return new V002Session.Receipt(time, sequence, Evidence.MODELED, value, value);
    }

    private static Instant earlier(Instant a, Instant b) {
        if (a == null) {
            return b;
        }
        return b != null && b.isBefore(a) ? b : a;
    }

    private static ObjectNode trade(LocalDate date, V002Session session, V001Session.Position position,
            V001Session.Closure closure) {
        ObjectNode trade = JsonNodeFactory.instance.objectNode().put("date", date.toString());
        if (position != null) {
            trade.put("side", position.pair().side().name())
                    .put("shortStrike", position.pair().shortStrike().intValueExact())
                    .put("longStrike", position.pair().longStrike().intValueExact())
                    .put("entryTime", position.entryDecision().toString())
                    .put("entryCredit", position.credit());
        }
        if (closure != null) {
            trade.put("exitReason", closure.reason().name())
                    .put("exitDebit", closure.debit())
                    .put("grossPnl", closure.gross())
                    .put("netPnl", closure.net())
                    .put("closedAt", closure.terminalAt().atZone(SessionInputs.EXCHANGE).toLocalTime().toString());
            if (closure.settlementSpot() != null) {
                trade.put("settlementSpot", closure.settlementSpot()).put("settlement", "FINAL_SPX_CLOSE_PROXY");
            }
        } else {
            trade.put("exitReason", "UNRESOLVED_" + session.state().name());
        }
        return trade;
    }

    private static ObjectNode assumptions(Variant variant, HistoricalRunConfig config, ResolvedPricer resolved) {
        ObjectNode a = JsonNodeFactory.instance.objectNode();
        a.put("strategy", V002Session.VERSION + " " + V002Session.REVISION);
        a.put("variant", variant.name());
        a.put("prices", "model estimates, not real quotes");
        a.put("strikes", "simulated five-point grid");
        a.put("fills", "simulated; one contract per leg");
        a.put("adversePointsPerLeg", config.adversePointsPerLeg());
        a.put("feePerContractLeg", config.fees().dollarsPerContractLeg());
        a.put("settlement", "final SPX close of the data file, not the official settlement value");
        a.put("spy", "not used: no qualified interval volume in archived data");
        a.put("vix", "stored label + 90 s; implausible points rejected; no manual exclusion ledger");
        a.put("add", "stored label + 90 s; a reading stamped on a bar end is too late for its slot");
        a.put("candles", "labels read as interval start times");
        a.put("calendar", "every data file is a full session unless listed in settings.earlyCloseDates");
        a.put("pnlUnit", "USD per one-contract spread");
        a.set("pricing", resolved.parameters());
        return a;
    }
}
