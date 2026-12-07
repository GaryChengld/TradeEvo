package com.tradeevo.strategies.odtespx;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * E023 outcome-free, entry-only coverage (research tool, not part of the production build). It calls the unchanged
 * {@link Evaluator} with a FLAT state on every entry-window step. It never builds a position, never calls
 * {@link BacktestReplay} and so never evaluates an exit, a mark after entry, a holding path, a payoff or a P&amp;L.
 */
public final class E023Coverage {

    static final LocalDate FIRST = LocalDate.of(2026, 4, 6);
    static final LocalDate LAST = LocalDate.of(2026, 11, 24);
    private static final JsonNodeFactory F = JsonNodeFactory.instance;
    private static final Pattern CANDIDATE_KEYS = Pattern.compile(
            "(call|put)(ShortStrike|Credit|ShortAboveWall|ShortBelowWall|Selection\\w+|ProvisionalShortStrike|LongDelta)");
    private static final Set<String> WALL_RULES = Set.of("call-short-above-wall", "put-short-below-wall");
    private static final Map<String, List<String>> REASONS = Map.of("FEASIBLE", List.of("OK"),
            "MISSING_MARKET_DATA", List.of("MD1", "MD2", "MD3"), "INVALID_PRICING", List.of("IP1", "IP2", "IP3"),
            "INCOMPLETE_SEARCH", List.of("IC1", "IC2", "IC3"), "SUPPORTED_NO_FEASIBLE_SPREAD", List.of("NF1"));

    private E023Coverage() {
    }

    /**
     * One scheduled evaluation. {@code reachable}: the live strategy would still be flat with an entry left when it got
     * here. {@code admitted}: the day's one real entry. Later OPEN results are potential candidates, never admissions.
     */
    record Step(Decision decision, boolean reachable, boolean admitted, String chosenSide) {
    }

    static void requireSupported(OdteSettings s, String strategyClass) {
        if (!OdteSpxCreditSpreadStrategy.class.getName().equals(strategyClass)) {
            throw new IllegalArgumentException("unsupported strategy class " + strategyClass);
        }
        if (s.maxEntriesPerDay() != 1 || s.entryConfirmationSteps() > 1) {
            throw new IllegalArgumentException("only maxEntriesPerDay 1 without entry confirmation is supported");
        }
    }

    static List<Step> scan(Evaluator evaluator, OdteSettings s, LocalTime close, DayData day) {
        if (day.dataError() != null) {
            throw new IllegalStateException("data error on " + day.date() + ": " + day.dataError());
        }
        EntryPolicy chooser = new ScoreEntryPolicy(null, s); // choose() reads the two scores only
        List<Step> steps = new ArrayList<>();
        boolean entered = false;
        for (LocalTime t = s.entryStart(); !t.isAfter(s.entryEnd()); t = t.plusMinutes(s.stepMinutes())) {
            Decision d = evaluator.evaluate(MarketView.at(day, t, s, close), TradingState.FLAT);
            boolean open = Decision.OPEN.equals(d.decision());
            if (!open && !Decision.NO_TRADE.equals(d.decision())) {
                throw new IllegalStateException("entry-only scan produced " + d.decision());
            }
            String chosen = chooser.choose(new EntryPolicy.Step(d.callScore(), d.putScore(), Map.of(), List.of(), null),
                    d.candidates()).side();
            steps.add(new Step(d, !entered, !entered && open, chosen));
            entered |= open;
        }
        return steps;
    }

    /** The entry fill of {@code BacktestReplay.entryFill}: model price (or the scenario's scaled credit) less slippage. */
    static double entryFill(OdteSettings s, double modelPrice) {
        PriceScenario scenario = s.priceScenario();
        return scenario == null ? modelPrice - s.slippage()
                : scenario.entryCredit(modelPrice, s.width()) - s.slippage();
    }

    static boolean evaluable(double fill) {
        return fill > 0;
    }

    static String vixGroup(double vix) {
        return vix < 15 ? "LOW" : vix < 25 ? "MEDIUM" : "HIGH";
    }

    /** The expected move of {@code BacktestReplay.trade}. */
    static double expectedMove(double spx, double vix, LocalTime t, LocalTime close) {
        double minutesLeft = Math.max(1, Duration.between(t, close).toMinutes());
        return spx * vix / 100 * Math.sqrt(minutesLeft / (252 * 390.0));
    }

    static Map<String, Object> marketFacts(Map<String, Object> facts) {
        Map<String, Object> out = new LinkedHashMap<>();
        facts.forEach((k, v) -> {
            if (!CANDIDATE_KEYS.matcher(k).matches()) {
                out.put(k, v);
            }
        });
        return out;
    }

    /** Consistency of the E023 facts with their frozen definitions (CREDIT only). */
    static List<String> definitionViolations(OdteSettings s, Decision d) {
        List<String> out = new ArrayList<>();
        Map<String, Object> f = d.facts();
        for (String side : List.of("call", "put")) {
            String status = (String) f.get(side + "SelectionStatus");
            String reason = (String) f.get(side + "SelectionReason");
            Candidate c = d.candidates().get(side);
            if (status == null || !REASONS.containsKey(status)) {
                out.add(side + ": no status");
                continue;
            }
            if (!REASONS.get(status).contains(reason)) {
                out.add(side + ": reason " + reason + " for " + status);
            }
            boolean feasible = status.equals("FEASIBLE");
            if (feasible != (c != null) || (c != null) != f.containsKey(side + "ShortStrike")) {
                out.add(side + ": candidate presence for " + status);
            }
            if ("IC2".equals(reason) != f.containsKey(side + "ProvisionalShortStrike")) {
                out.add(side + ": provisional presence for " + reason);
            }
            if (feasible != f.containsKey(side + "LongDelta")) {
                out.add(side + ": long delta presence for " + status);
            }
            int universe = (Integer) f.get(side + "SelectionUniverse");
            int structural = (Integer) f.get(side + "SelectionStructural");
            int unresolved = (Integer) f.get(side + "SelectionUnresolved");
            if (unresolved < 0 || unresolved + structural > universe) {
                out.add(side + ": counts");
            }
            if (c != null && feasible) {
                double adjusted = Math.min(s.width(), c.price()) - s.slippage();
                if (adjusted < s.creditBandLow() || adjusted > s.creditBandHigh() || unresolved != 0
                        || (Integer) f.get(side + "SelectionInBand") < 1) {
                    out.add(side + ": FEASIBLE outside its definition");
                }
            }
            Boolean wall = (Boolean) f.get(side + (side.equals("call") ? "ShortAboveWall" : "ShortBelowWall"));
            if (wall != null && c != null) {
                double level = (Double) f.get(side + "Wall");
                if (wall != (side.equals("call") ? c.shortStrike() >= level : c.shortStrike() <= level)) {
                    out.add(side + ": wall fact");
                }
            }
        }
        return out;
    }

    // ---- run ----

    private record Setup(String file, String sha, StrategyConfig config, OdteSettings s, Evaluator evaluator,
            LocalTime close, OptionDeltas deltas) {
    }

    private static final ObjectMapper MAPPER = new ObjectMapper().findAndRegisterModules();

    private static String sha(Path p) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p)));
    }

    private static Setup setup(SpreadPricers pricers, String file) throws Exception {
        StrategyConfig config = MAPPER.readValue(Path.of(file).toFile(), StrategyConfig.class);
        StrategyEngine.create(List.of(new OdteSpxCreditSpreadStrategy(pricers))).requireValid(config);
        OdteSettings s = OdteSettings.parse(config.settingsOrEmpty());
        requireSupported(s, config.strategyClass());
        ResolvedPricer resolved = pricers.create(s.pricing());
        RuleSet rules = new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(config.rules());
        OptionDeltas deltas = (OptionDeltas) resolved.pricer();
        Evaluator evaluator = new Evaluator(rules, s, new StrikeSelector(s, resolved.pricer(), deltas), resolved.pricer());
        return new Setup(file, sha(Path.of(file)), config, s, evaluator,
                OdteSpxCreditSpreadStrategy.expiration(resolved), deltas);
    }

    private static ObjectNode side(Setup a, Decision d, String side) {
        ObjectNode n = F.objectNode();
        Map<String, Object> f = d.facts();
        String status = (String) f.get(side + "SelectionStatus");
        if (status != null) {
            n.put("status", status).put("reason", (String) f.get(side + "SelectionReason"))
                    .put("universe", (Integer) f.get(side + "SelectionUniverse"))
                    .put("structural", (Integer) f.get(side + "SelectionStructural"))
                    .put("unresolved", (Integer) f.get(side + "SelectionUnresolved"))
                    .put("inBand", (Integer) f.get(side + "SelectionInBand"))
                    .put("provisional", f.containsKey(side + "ProvisionalShortStrike"));
        }
        Candidate c = d.candidates().get(side);
        n.put("candidate", c != null);
        Boolean wall = (Boolean) f.get(side + (side.equals("call") ? "ShortAboveWall" : "ShortBelowWall"));
        if (wall != null) {
            n.put("wall", wall.booleanValue());
        }
        if (c != null) {
            geometry(n, a, d, c);
        }
        return n;
    }

    /** Distances and credits only: no spot level and no strike is written here. */
    private static void geometry(ObjectNode n, Setup a, Decision d, Candidate c) {
        double spx = (Double) d.facts().get("spx");
        double vix = (Double) d.facts().get("vix");
        boolean call = c.direction() == SpreadDirection.BEAR_CALL;
        double em = expectedMove(spx, vix, d.time(), a.close());
        double distance = call ? c.shortStrike() - spx : spx - c.shortStrike();
        n.put("adjustedCredit", entryFill(a.s(), c.price())).put("shortDelta", c.shortDelta())
                .put("longDelta", a.deltas().delta(spx, c.longStrike(), vix, d.time(), c.direction().optionType()))
                .put("distance", distance).put("expectedMove", em).put("distanceEm", distance / em);
    }

    private static ObjectNode decisionRecord(Setup a, Step step) {
        Decision d = step.decision();
        ObjectNode n = F.objectNode().put("decision", d.decision()).put("reason", d.reason())
                .put("chosenSide", step.chosenSide()).put("callScore", d.callScore()).put("putScore", d.putScore());
        n.set("ruleResults", MAPPER.valueToTree(d.ruleResults()));
        n.set("call", side(a, d, "call"));
        n.set("put", side(a, d, "put"));
        return n;
    }

    private static ObjectNode entry(Setup a, LocalDate date, Decision d, Map<String, Setup> cells) {
        Candidate c = d.candidate();
        double spx = (Double) d.facts().get("spx");
        double vix = (Double) d.facts().get("vix");
        ObjectNode n = F.objectNode().put("date", date.toString()).put("time", d.time().toString())
                .put("side", ResultJson.side(c.direction())).put("shortStrike", c.shortStrike())
                .put("longStrike", c.longStrike()).put("entryPrice", c.price()).put("spxAtEntry", spx)
                .put("vixAtEntry", vix).put("vixGroup", vixGroup(vix))
                .put("minutesToClose", Duration.between(d.time(), a.close()).toMinutes())
                .put("callScore", d.callScore()).put("putScore", d.putScore())
                .put("belowMinCredit", c.price() < a.s().minCredit());
        geometry(n, a, d, c);
        n.set("ruleResults", MAPPER.valueToTree(d.ruleResults()));
        n.set("quality", MAPPER.valueToTree(d.quality()));
        n.set("facts", MAPPER.valueToTree(d.facts()));
        if (!cells.isEmpty()) {
            ObjectNode valuations = n.putObject("cells");
            cells.forEach((name, cell) -> {
                double fill = entryFill(cell.s(), c.price());
                valuations.putObject(name).put("entryFill", fill).put("evaluable", evaluable(fill));
            });
        }
        return n;
    }

    private static Map<String, String> options(String[] args) {
        Map<String, String> out = new LinkedHashMap<>();
        for (int i = 0; i < args.length; i += 2) {
            out.put(args[i], args[i + 1]);
        }
        return out;
    }

    /**
     * {@code --mode verify|coverage --pricing F --data-dir D --expected F --config F --cells name=F,... [--reference F]
     * --out F}. Reads the data files of 2026-04-06..2026-11-24 only; the output is create-only.
     */
    public static void main(String[] args) throws Exception {
        Map<String, String> o = options(args);
        boolean coverage = o.get("--mode").equals("coverage");
        if (!coverage && !o.get("--mode").equals("verify")) {
            throw new IllegalArgumentException("--mode verify|coverage");
        }
        SpreadPricers pricers = new SpreadPricers(Path.of(o.get("--pricing")), MAPPER);
        Setup main = setup(pricers, o.get("--config"));
        Setup ref = coverage ? setup(pricers, o.get("--reference")) : null;
        Map<String, Setup> cells = new LinkedHashMap<>();
        for (String pair : o.get("--cells").split(",")) {
            cells.put(pair.substring(0, pair.indexOf('=')), setup(pricers, pair.substring(pair.indexOf('=') + 1)));
        }
        long began = System.nanoTime();
        DataSet data = new DataRepository(Path.of(o.get("--data-dir")), MAPPER).load(main.config().effectiveDataset(),
                FIRST, LAST);
        JsonNode expected = MAPPER.readTree(Path.of(o.get("--expected")).toFile());
        if (data.files().size() != expected.size()) {
            throw new IllegalStateException("input file count " + data.files().size());
        }
        for (DataFile file : data.files()) { // identity of every input before anything is evaluated
            if (!CanonicalJson.sha256(file.content()).equals(expected.path(file.date().toString()).asText())) {
                throw new IllegalStateException("input identity " + file.date());
            }
        }
        double loadSeconds = (System.nanoTime() - began) / 1e9;

        ArrayNode steps = F.arrayNode();
        ArrayNode entries = F.arrayNode();
        ArrayNode refEntries = F.arrayNode();
        ArrayNode noEntry = F.arrayNode();
        ArrayNode violations = F.arrayNode();
        int marketMismatch = 0;
        int scheduled = 0;
        long mainNanos = 0;
        long refNanos = 0;
        for (DataFile file : data.files()) {
            DayData day = DayData.parse(file.date(), file.content(), main.s().vixLimits(), false);
            long a = System.nanoTime();
            List<Step> mine = scan(main.evaluator(), main.s(), main.close(), day);
            mainNanos += System.nanoTime() - a;
            Map<LocalTime, Step> reference = new LinkedHashMap<>();
            if (coverage) {
                long b = System.nanoTime();
                for (Step step : scan(ref.evaluator(), ref.s(), ref.close(), day)) {
                    reference.put(step.decision().time(), step);
                    if (step.admitted()) {
                        refEntries.add(entry(ref, file.date(), step.decision(), Map.of()));
                    }
                }
                refNanos += System.nanoTime() - b;
            }
            boolean entered = false;
            for (Step step : mine) {
                Decision d = step.decision();
                scheduled++;
                if (step.admitted()) {
                    entered = true;
                    entries.add(entry(main, file.date(), d, cells));
                }
                if (!coverage) {
                    ObjectNode row = ResultJson.trace(d, file.date());
                    row.put("reachable", step.reachable()).put("admitted", step.admitted());
                    steps.add(row);
                    continue;
                }
                Step r = reference.get(d.time());
                if (!marketFacts(d.facts()).equals(marketFacts(r.decision().facts()))
                        || !d.quality().equals(r.decision().quality())
                        || d.ruleResults().entrySet().stream().anyMatch(e -> !WALL_RULES.contains(e.getKey())
                                && !e.getValue().equals(r.decision().ruleResults().get(e.getKey())))) {
                    marketMismatch++;
                }
                if (main.s().strikeSelection() == StrikeSelection.CREDIT) {
                    for (String v : definitionViolations(main.s(), d)) {
                        violations.add(file.date() + " " + d.time() + " " + v);
                    }
                    for (String s : List.of("call", "put")) {
                        Candidate c = d.candidates().get(s);
                        if (c != null && !d.facts().get(s + "LongDelta").equals(main.deltas().delta(
                                (Double) d.facts().get("spx"), c.longStrike(), (Double) d.facts().get("vix"), d.time(),
                                c.direction().optionType()))) {
                            violations.add(file.date() + " " + d.time() + " " + s + ": long delta value");
                        }
                    }
                }
                ObjectNode row = F.objectNode().put("date", file.date().toString()).put("time", d.time().toString())
                        .put("reachable", step.reachable()).put("admitted", step.admitted());
                Double vix = (Double) d.facts().get("vix");
                row.put("vixGroup", vix == null ? null : vixGroup(vix));
                row.put("spxAndVixValid", d.facts().containsKey("spx") && vix != null);
                row.put("wallsValid", d.facts().containsKey("callWall"));
                row.setAll(decisionRecord(main, step));
                row.set("ref", decisionRecord(ref, r));
                steps.add(row);
            }
            if (!entered) {
                noEntry.add(file.date().toString());
            }
        }

        ObjectNode doc = F.objectNode().put("format", "e023-entry-coverage/1").put("mode", o.get("--mode"))
                .put("config", Path.of(main.file()).getFileName().toString()).put("configSha256", main.sha())
                .put("strategyHash", com.tradeevo.core.engine.RunManifest.strategyHash(main.config()));
        if (coverage) {
            doc.put("reference", Path.of(ref.file()).getFileName().toString()).put("referenceSha256", ref.sha());
        }
        ObjectNode cellShas = doc.putObject("cellSha256");
        cells.forEach((name, cell) -> cellShas.put(name, cell.sha()));
        doc.putObject("input").put("files", data.files().size()).put("first", FIRST.toString()).put("last",
                LAST.toString());
        doc.put("scheduledEvaluations", scheduled);
        doc.putObject("checks").put("marketFactMismatchSteps", marketMismatch).set("definitionViolations", violations);
        doc.putObject("timing").put("loadSeconds", loadSeconds).put("evaluateSeconds", mainNanos / 1e9)
                .put("referenceEvaluateSeconds", refNanos / 1e9);
        doc.set("noEntryDates", noEntry);
        doc.set("entries", entries);
        if (coverage) {
            doc.set("referenceEntries", refEntries);
        }
        doc.set("steps", steps);
        Files.write(Path.of(o.get("--out")), (MAPPER.writeValueAsString(doc) + "\n").getBytes("UTF-8"),
                StandardOpenOption.CREATE_NEW);
        System.out.println("scheduled " + scheduled + " entries " + entries.size() + " noEntry " + noEntry.size()
                + " marketMismatch " + marketMismatch + " violations " + violations.size());
        if (marketMismatch != 0 || !violations.isEmpty()) {
            System.exit(1);
        }
    }
}
