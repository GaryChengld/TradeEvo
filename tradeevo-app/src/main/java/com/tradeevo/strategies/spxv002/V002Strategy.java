package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Stream;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.error.InvalidDataException;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.engine.RunManifest.DataFileHash;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.strategy.PriorData;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.Strategy;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;
import com.tradeevo.market.NyseCalendar;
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
 * Runs the V002 r5 rules ({@link V002Session}) over daily RADARS files, with the conventions of the
 * historical runs: model leg prices on a simulated five-point strike grid, simulated fills, and settlement of a
 * position still open at the close against the final SPX close. The rules are fixed in code; a config only selects
 * the variant, whether the harvest exit is enabled (directly or by profile), fees and pricing.
 */
@Component
public class V002Strategy implements Strategy {

    /** The variants that can run on archived data; the forward variants need natively delivered readings. */
    static final List<Variant> VARIANTS = List.of(Variant.EP_H1, Variant.EP_H2, Variant.EP_H3, Variant.E0_H);
    private static final Set<String> SETTINGS = Set.of("variant", "feePerContractLeg", "pricing",
            "harvestEnabled", "profiles", "defaultProfile", "profile");
    private static final String STRATEGY_VERSION = "V002";
    /** How far back to look for the previous session file. */
    private static final int MAX_DAYS_BACK = 15;
    private static final BigDecimal DEFAULT_FEE = new BigDecimal("1.50");
    private static final BigDecimal STRIKE_STEP = BigDecimal.valueOf(5);
    private static final DateTimeFormatter EASTERN_TIMESTAMP =
            DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm[:ss] 'ET'").withResolverStyle(ResolverStyle.STRICT);
    /** Late enough for every fill report, the final bar and the settlement to have arrived. */
    private static final LocalTime HORIZON = LocalTime.of(16, 20);

    private final SpreadPricers pricers;

    private final PreviousSessionLevels levelsCache;

    @Autowired
    public V002Strategy(SpreadPricers pricers, PreviousSessionLevels levelsCache) {
        this.pricers = pricers;
        this.levelsCache = levelsCache;
    }

    /** With a cache of its own, for use without Spring. */
    public V002Strategy(SpreadPricers pricers) {
        this(pricers, new PreviousSessionLevels());
    }

    @Override
    public String description() {
        return "SPX 0DTE credit spreads, V002 r5 rules. Data: one ODTE-SPX daily JSON file "
                + "(timestamp, market_data.spx.candles_5m, market_data.other_indexes_history); the previous "
                + "session's file is read from the data directory.";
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
        validateHarvest(settings, errors);
        return errors;
    }

    private static void validateHarvest(JsonNode settings, List<String> errors) {
        JsonNode harvest = settings.get("harvestEnabled");
        if (harvest != null && !harvest.isBoolean()) {
            errors.add("settings.harvestEnabled: must be true or false");
        }
        JsonNode profiles = settings.get("profiles");
        if (profiles != null && !profiles.isObject()) {
            errors.add("settings.profiles: must be an object of named profiles");
            return;
        }
        if (profiles != null) {
            if (harvest != null) {
                errors.add("settings.harvestEnabled: set it in the profiles, not beside them");
            }
            profiles.fields().forEachRemaining(entry -> {
                String path = "settings.profiles." + entry.getKey();
                if (!entry.getValue().isObject()) {
                    errors.add(path + ": must be an object");
                    return;
                }
                entry.getValue().fields().forEachRemaining(field -> {
                    if (!field.getKey().equals("harvestEnabled")) {
                        errors.add(path + "." + field.getKey() + ": unknown setting");
                    } else if (!field.getValue().isBoolean()) {
                        errors.add(path + ".harvestEnabled: must be true or false");
                    }
                });
            });
        }
        for (String key : List.of("defaultProfile", "profile")) {
            JsonNode name = settings.get(key);
            if (name != null && (!name.isTextual() || profiles == null || !profiles.has(name.textValue()))) {
                errors.add("settings." + key + ": must name one of settings.profiles");
            }
        }
    }

    /** @param name the profile in effect, or null when the config selects none */
    private record Exits(String name, boolean harvestEnabled) {
    }

    /** The selected profile, else the default one, else the setting itself; harvest is enabled when unstated. */
    private static Exits exits(JsonNode settings) {
        JsonNode name = settings.has("profile") ? settings.get("profile") : settings.get("defaultProfile");
        JsonNode source = name == null ? settings : settings.path("profiles").path(name.textValue());
        return new Exits(name == null ? null : name.textValue(), source.path("harvestEnabled").asBoolean(true));
    }

    @Override
    public PriorData priorData(StrategyConfig config, List<DataFile> data, SessionSource sessions) {
        if (data.size() == 1 && data.getFirst().date() == null) {
            return evaluationPriorData(data.getFirst(), config.effectiveDataset(), sessions);
        }
        Map<LocalDate, DataFile> supplied = new LinkedHashMap<>();
        data.stream().filter(file -> file.date() != null).forEach(file -> supplied.put(file.date(), file));

        Map<LocalDate, DataFile> earlier = new TreeMap<>();
        Map<LocalDate, String> unreadable = new LinkedHashMap<>();
        // Keeps every file read from outside the range, and why one could not be, so that run() sees the same.
        SessionSource recording = new SessionSource() {
            @Override
            public Optional<DataFile> find(String dataset, LocalDate date) {
                try {
                    Optional<DataFile> found = sessions.find(dataset, date);
                    found.ifPresent(file -> earlier.put(date, file));
                    return found;
                } catch (InvalidDataException e) {
                    unreadable.put(date, e.getMessage());
                    throw e;
                }
            }

            @Override
            public boolean isClosed(String dataset, LocalDate date) {
                return sessions.isClosed(dataset, date); // looking is not depending: nothing is recorded
            }
        };
        for (DataFile file : data) {
            LocalDate date = file.date();
            if (!isSession(file, date) || isEarlyClose(date)) {
                continue; // not traded, so nothing is needed for it
            }
            try {
                DataFile previous = previousSession(date, supplied, config.effectiveDataset(), recording);
                priorSession(previous, date);
            } catch (InvalidDataException e) {
                // skipped in run()
            }
        }
        PriorData found = PriorData.of(List.copyOf(earlier.values()));
        return new PriorData(found.fingerprints(), found.files(), new Unreadable(unreadable));
    }

    /** The outside-range files a backtest could not parse, with the reason. */
    private record Unreadable(Map<LocalDate, String> reasons) {
    }

    /**
     * For an evaluation: the levels of exactly the previous trading session by the exchange calendar, cached. An
     * earlier session is never used in its place. The target must itself be a trading day, which is checked before
     * anything earlier is looked at. A closed-day file marks a closure the calendar does not know.
     */
    private PriorData evaluationPriorData(DataFile file, String dataset, SessionSource sessions) {
        LocalDate date = dateOf(file);
        if (!isTradingDay(date) || DataRepository.isClosedMarker(file.content())
                || sessions.isClosed(dataset, date)) {
            throw new InvalidDataException("V002: " + date + " is not a trading session (weekend, market holiday "
                    + "or closure)");
        }
        if (isEarlyClose(date)) {
            return PriorData.NONE; // not traded
        }
        List<DataFileHash> fingerprints = new ArrayList<>();
        LocalDate candidate = date;
        for (int back = 1; back <= MAX_DAYS_BACK; back++) {
            candidate = date.minusDays(back);
            if (!isTradingDay(candidate)) {
                continue;
            }
            var cached = levelsCache.get(sessions, dataset, candidate, isEarlyClose(candidate),
                    previous -> PriorLevels.from(priorSession(previous, date)));
            if (cached.isPresent()) {
                fingerprints.add(new DataFileHash(candidate, cached.get().sha256()));
                Collections.reverse(fingerprints);
                return new PriorData(fingerprints, List.of(), cached.get());
            }
            var closed = sessions.find(dataset, candidate);
            if (closed.isEmpty() || !DataRepository.isClosedMarker(closed.get().content())) {
                break;
            }
            fingerprints.add(new DataFileHash(candidate, CanonicalJson.sha256(closed.get().content())));
        }
        throw new InvalidDataException("V002: previous session " + candidate + " required by " + date
                + " is missing: no " + dataset + "/" + candidate + ".json in the data directory");
    }

    private static boolean isTradingDay(LocalDate date) {
        try {
            return NyseCalendar.isTradingDay(date);
        } catch (IllegalArgumentException e) {
            throw new InvalidDataException("V002: " + e.getMessage(), e);
        }
    }

    private static boolean isEarlyClose(LocalDate date) {
        return isTradingDay(date) && NyseCalendar.isEarlyClose(date);
    }

    /** Whether the file's date is a session: a calendar trading day that the file does not mark closed. */
    private static boolean isSession(DataFile file, LocalDate date) {
        return isTradingDay(date) && !DataRepository.isClosedMarker(file.content());
    }

    private static boolean isWeekend(LocalDate date) {
        return date.getDayOfWeek() == DayOfWeek.SATURDAY || date.getDayOfWeek() == DayOfWeek.SUNDAY;
    }

    /** The file's date; for request data, the date of the instant it is evaluated as of. */
    private static LocalDate dateOf(DataFile file) {
        return file.date() != null ? file.date() : asOf(file).atZone(SessionInputs.EXCHANGE).toLocalDate();
    }

    /** {@code data.timestamp}: {@code yyyy-MM-dd HH:mm[:ss] ET}, or ISO-8601 with an offset. */
    private static Instant asOf(DataFile file) {
        String timestamp = file.content().path("timestamp").asText();
        try {
            return timestamp.endsWith(" ET")
                    ? LocalDateTime.parse(timestamp, EASTERN_TIMESTAMP).atZone(SessionInputs.EXCHANGE).toInstant()
                    : OffsetDateTime.parse(timestamp).toInstant();
        } catch (DateTimeParseException e) {
            throw new InvalidDataException("V002: data.timestamp must be the time to evaluate as of, "
                    + "\"yyyy-MM-dd HH:mm[:ss] ET\" or ISO-8601 with an offset");
        }
    }

    /**
     * The file of the latest trading day before {@code date} that has one and is not a closed-day marker. A file dated
     * on a non-trading day is never used. A trading day without a file is passed over: its data is missing.
     */
    private static DataFile previousSession(LocalDate date, Map<LocalDate, DataFile> supplied, String dataset,
            SessionSource sessions) {
        for (int back = 1; back <= MAX_DAYS_BACK; back++) {
            LocalDate candidate = date.minusDays(back);
            if (!isTradingDay(candidate)) {
                // Never a source. A closed-day marker there is still noted, so it is not reported as a gap.
                if (!isWeekend(candidate) && !supplied.containsKey(candidate)
                        && sessions.isClosed(dataset, candidate)) {
                    sessions.find(dataset, candidate);
                }
                continue;
            }
            Optional<DataFile> file;
            try {
                file = supplied.containsKey(candidate) ? Optional.of(supplied.get(candidate))
                        : sessions.find(dataset, candidate);
            } catch (InvalidDataException e) {
                // The file is there but cannot be parsed: that is the reason to report, not an older session.
                throw new InvalidDataException("V002: previous session " + candidate + " required by " + date
                        + " is invalid: " + e.getMessage(), e);
            }
            if (file.isPresent() && !DataRepository.isClosedMarker(file.get().content())) {
                return file.get();
            }
        }
        throw new InvalidDataException("V002: previous session required by " + date + " is missing: no " + dataset
                + " file in the " + MAX_DAYS_BACK + " days before it");
    }

    /**
     * The previous session's bars. Every five-minute bar to its close must be valid, except that the 09:30 bar may
     * be absent, for which V002 has a frozen fallback.
     */
    private static PriorSession priorSession(DataFile file, LocalDate requiredBy) {
        String dependency = "V002: previous session " + file.date() + " required by " + requiredBy;
        boolean earlyClose = isEarlyClose(file.date());
        CalendarDay day = new CalendarDay(file.date(), earlyClose ? Day.EARLY_CLOSE : Day.NORMAL);
        LocalTime close = earlyClose ? NyseCalendar.EARLY_CLOSE : NyseCalendar.REGULAR_CLOSE;
        Bars bars = new Bars(day, Timing.R4.barGrace());
        try {
            var history = HistoricalObservations.project(file.content(), day, Evidence.MODELED, false).history();
            bars.advance(close, day.at(close).plus(Timing.R4.barGrace()), history.bars());
        } catch (IllegalArgumentException e) {
            throw new InvalidDataException(dependency + " is invalid: " + e.getMessage(), e);
        }
        List<String> unusable = new ArrayList<>();
        List<BarCheck> checks = bars.checks();
        for (int i = 0; i < checks.size(); i++) {
            BarStatus status = checks.get(i).status();
            if (status != BarStatus.VALID && !(i == 0 && status == BarStatus.MISSING)) {
                unusable.add(SessionInputs.slotEnd(i + 1).minusMinutes(5).toString());
            }
        }
        if (!unusable.isEmpty()) {
            throw new InvalidDataException(dependency + " is incomplete: missing or invalid 5-minute SPX bar(s) "
                    + "starting " + String.join(", ", unusable.subList(0, Math.min(10, unusable.size())))
                    + (unusable.size() > 10 ? " and " + (unusable.size() - 10) + " more" : ""));
        }
        return new PriorSession(file.date(), close, earlyClose, checks, Evidence.MODELED, "previous session file");
    }

    private static Variant variant(JsonNode settings) {
        String name = settings.path("variant").asText();
        return VARIANTS.stream().filter(v -> v.name().equals(name)).findFirst().orElse(null);
    }

    /** One day's inputs, ready to be delivered in visibility order. */
    private record Prepared(CalendarDay day, V001Session.History history,
            List<HistoricalObservations.AddRow> add, Series series, List<Snapshot> snapshots,
            Execution.Settlement settlement, List<Input> inputs) {
    }

    private record Input(Instant available, Object value) {
    }

    @Override
    public StrategyResult run(StrategyRunContext context) {
        JsonNode settings = context.settings();
        Variant variant = variant(settings);
        Exits exits = exits(settings);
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
        Map<LocalDate, DataFile> available = new LinkedHashMap<>();
        Stream.concat(context.priorData().files().stream(), context.data().stream())
                .filter(f -> f.date() != null)
                .forEach(f -> available.put(f.date(), f));
        List<LocalDate> skipped = new ArrayList<>();
        List<String> gaps = new ArrayList<>();
        List<LocalDate> nonTrading = new ArrayList<>();

        for (DataFile file : context.data()) {
            LocalDate date = dateOf(file);
            if (!isSession(file, date)) {
                nonTrading.add(date);
                sessions.addObject().put("date", date.toString()).put("outcome", "NON_TRADING_DAY_NOT_TRADED")
                        .put("reason", "weekend, market holiday or closure");
                continue;
            }
            Instant asOf = file.date() == null ? asOf(file) : null;
            if (isEarlyClose(date)) {
                sessions.addObject().put("date", date.toString()).put("outcome", "EARLY_CLOSE_NOT_TRADED");
                continue;
            }
            PriorSession prior = null;
            PreviousSessionLevels.Levels cached =
                    context.priorData().derived() instanceof PreviousSessionLevels.Levels levels ? levels : null;
            if (cached == null) {
                try {
                    Map<LocalDate, String> unreadable =
                            context.priorData().derived() instanceof Unreadable u ? u.reasons() : Map.of();
                    SessionSource recorded = (dataset, day) -> {
                        if (unreadable.containsKey(day)) {
                            throw new InvalidDataException(unreadable.get(day));
                        }
                        return Optional.empty();
                    };
                    DataFile previous = previousSession(date, available, context.config().effectiveDataset(), recorded);
                    prior = priorSession(previous, date);
                } catch (InvalidDataException e) {
                    skipped.add(date);
                    sessions.addObject().put("date", date.toString()).put("outcome", "SKIPPED_NO_PREVIOUS_SESSION")
                            .put("reason", e.getMessage());
                    continue;
                }
                // A weekday passed over without a closed-day file is a holiday or missing data: say so.
                if (prior.date().plusDays(1).datesUntil(date).anyMatch(d -> !isWeekend(d)
                        && !(available.containsKey(d) && DataRepository.isClosedMarker(available.get(d).content())))) {
                    gaps.add(date + " used " + prior.date());
                }
            }
            LocalDate previousDate = cached == null ? prior.date() : cached.date();
            Prepared prepared;
            try {
                prepared = prepare(new DataFile(date, file.content()), config, observed, asOf);
            } catch (IllegalArgumentException e) {
                dataErrors.addObject().put("date", date.toString()).put("error", e.getMessage());
                continue;
            }
            rejectedVix += (int) prepared.history().vix().stream().filter(v -> !v.usable()).count();

            Executed executed = execute(context, variant, exits.harvestEnabled(), prior,
                    cached == null ? null : cached.levels(), prepared, config, asOf);
            V002Session session = executed.session();

            V001Session.Closure closure = session.closure();
            V001Session.Position position = executed.position();
            boolean finished = session.state() == V001Session.State.CLOSED
                    || session.state() == V001Session.State.DONE_NO_TRADE;
            ObjectNode day = sessions.addObject().put("date", date.toString()).put("state", session.state().name())
                    .put("previousSession", previousDate.toString());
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
        }

        Map<String, Number> metrics = new LinkedHashMap<>();
        metrics.put("sessions", sessions.size() - nonTrading.size());
        metrics.put("trades", trades.size());
        metrics.put("grossPnlTotal", gross);
        metrics.put("netPnlTotal", net);
        metrics.put("unresolved", unresolved);
        metrics.put("daysWithDataErrors", dataErrors.size());
        metrics.put("daysSkipped", skipped.size());
        metrics.put("vixRejections", rejectedVix);
        ObjectNode details = JsonNodeFactory.instance.objectNode();
        details.set("trades", trades);
        details.set("sessions", sessions);
        details.set("dataErrors", dataErrors);
        List<String> warnings = new ArrayList<>();
        if (!dataErrors.isEmpty()) {
            warnings.add(dataErrors.size() + " day(s) had unreadable data and were not traded");
        }
        if (!nonTrading.isEmpty()) {
            warnings.add(nonTrading.size() + " data file(s) on non-trading days were not traded: "
                    + String.join(", ", nonTrading.stream().map(LocalDate::toString).toList()));
        }
        if (!skipped.isEmpty()) {
            warnings.add(skipped.size() + " day(s) skipped for lack of a usable previous session: "
                    + String.join(", ", skipped.stream().map(LocalDate::toString).toList()));
        }
        if (!gaps.isEmpty()) {
            warnings.add("weekday(s) without a usable file before the previous session (holiday or missing data): "
                    + String.join(", ", gaps));
        }
        if (unresolved > 0) {
            warnings.add(unresolved + " session(s) did not reach a final state; their P&L is not in the totals");
        }
        ObjectNode assumptions = assumptions(variant, exits, config, resolved);
        if (context.mode() == RunMode.EVALUATION && context.data().getFirst().date() == null) {
            assumptions.put("evaluationAsOf", asOf(context.data().getFirst()).toString());
        }
        return new StrategyResult(metrics, details, warnings, assumptions);
    }

    private static HistoricalRunConfig runConfig(JsonNode settings, ResolvedPricer resolved) {
        BigDecimal fee = settings.has("feePerContractLeg") ? settings.get("feePerContractLeg").decimalValue()
                : DEFAULT_FEE;
        var fees = new HistoricalRunConfig.Fees(fee.signum() == 0 ? HistoricalRunConfig.FeeKind.EXPLICIT_ZERO
                : HistoricalRunConfig.FeeKind.CONFIGURED, fee, "strategy settings (USD per filled contract-leg)");
        return HistoricalRunConfig.candidate(fees, HistoricalRunConfig.Model.from(resolved, "TradeEvo pricing file"));
    }

    /** @param asOf nothing available after this instant is used; null for a whole backtest day */
    private static Prepared prepare(DataFile file, HistoricalRunConfig config, boolean observed, Instant asOf) {
        CalendarDay day = new CalendarDay(file.date(), Day.NORMAL);
        var projection = HistoricalObservations.project(file.content(), day, Evidence.MODELED, observed);
        var history = qualifyVix(visible(projection.history(), asOf));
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
            if (row.modeledVisibility() != null && (asOf == null || !row.modeledVisibility().isAfter(asOf))) {
                inputs.add(new Input(row.modeledVisibility(), row));
            }
        }
        if (asOf != null) {
            inputs.removeIf(input -> input.available().isAfter(asOf));
        }
        inputs.sort(Comparator.comparing(Input::available)); // stable: equal times keep the order above
        var add = asOf == null ? projection.addRows() : projection.addRows().stream()
                .filter(row -> row.label() == null || !row.label().plusSeconds(90).isAfter(asOf)).toList();
        return new Prepared(day, history, add, series, snapshots, settlement, inputs);
    }

    /** The observations available by {@code asOf}, under their unchanged modeled availability. */
    private static V001Session.History visible(V001Session.History history, Instant asOf) {
        if (asOf == null) {
            return history;
        }
        return new V001Session.History(history.bars().stream().filter(b -> !b.available().isAfter(asOf)).toList(),
                history.vix().stream().filter(v -> !v.available().isAfter(asOf)).toList(), history.listings(),
                history.snapshots());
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
    private static Executed execute(StrategyRunContext context, Variant variant, boolean harvestEnabled,
            PriorSession prior, PriorLevels priorLevels, Prepared prepared, HistoricalRunConfig config, Instant asOf) {
        CalendarDay day = prepared.day();
        var simulator = new HistoricalAtomicSimulator(prepared.series(), day.at(SessionInputs.CLOSE), config,
                prepared.snapshots());
        var session = new V002Session(new SessionContext(day, SessionInputs.CLOSE, prior, "data file dates"), variant,
                Evidence.MODELED, null, prepared.add(), null, simulator, context.observer(), harvestEnabled, priorLevels);
        List<Input> inputs = prepared.inputs();
        // An evaluation processes nothing after the instant it is as of: no decision, fill, exit or settlement.
        Instant horizon = asOf != null && asOf.isBefore(day.at(HORIZON)) ? asOf : day.at(HORIZON);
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

    private static ObjectNode assumptions(Variant variant, Exits exits, HistoricalRunConfig config,
            ResolvedPricer resolved) {
        ObjectNode a = JsonNodeFactory.instance.objectNode();
        a.put("strategy", V002Session.VERSION + " " + V002Session.REVISION);
        a.put("strategyVersion", STRATEGY_VERSION);
        a.put("variant", variant.name());
        if (exits.name() != null) {
            a.put("profile", exits.name());
        }
        a.put("harvestEnabled", exits.harvestEnabled());
        a.put("previousSession", "levels from the previous trading session's file in the data directory");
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
        a.put("calendar", "NYSE calendar from " + NyseCalendar.FIRST_SUPPORTED + "; early-close sessions are not traded");
        a.put("pnlUnit", "USD per one-contract spread");
        a.set("pricing", resolved.parameters());
        return a;
    }
}
