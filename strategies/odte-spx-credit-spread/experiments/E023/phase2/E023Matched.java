package com.tradeevo.strategies.odtespx;

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricers;

/**
 * E023 PCV2 Level 2: the production {@link StrikeSelector} on injected market inputs (exact spot, VIX and second of day of
 * Track B), at the PCV2 and the common entry slippage, at Track B's clock and at the 5-minute label. It also records what
 * Track A itself sees at that label. Selection only: no position, exit or later price.
 * {@code --pricing F --config F --data-dir D --expected F --inputs F --out F}
 */
public final class E023Matched {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private E023Matched() {
    }

    public static void main(String[] args) throws Exception {
        Map<String, String> o = new HashMap<>();
        for (int i = 0; i < args.length; i += 2) {
            o.put(args[i], args[i + 1]);
        }
        SpreadPricers pricers = new SpreadPricers(Path.of(o.get("--pricing")), MAPPER);
        ObjectNode json = (ObjectNode) MAPPER.readTree(Path.of(o.get("--config")).toFile());
        StrategyConfig config = MAPPER.treeToValue(json, StrategyConfig.class);
        OdteSettings base = OdteSettings.parse(config.settingsOrEmpty());
        Map<String, StrikeSelector> selectors = new LinkedHashMap<>();
        for (String cost : List.of("0.025", "0.05")) {
            ObjectNode settings = ((ObjectNode) json.get("settings")).deepCopy();
            settings.put("slippage", Double.parseDouble(cost));
            OdteSettings s = OdteSettings.parse(settings);
            if (s.strikeSelection() != StrikeSelection.CREDIT || s.slippage() != Double.parseDouble(cost)) {
                throw new IllegalStateException("settings");
            }
            ResolvedPricer resolved = pricers.create(s.pricing());
            selectors.put(cost, new StrikeSelector(s, resolved.pricer(), (OptionDeltas) resolved.pricer()));
        }
        JsonExpected.check(o);
        DataRepository repository = new DataRepository(Path.of(o.get("--data-dir")), MAPPER);
        Map<LocalDate, DayData> days = new HashMap<>();
        for (DataFile file : repository.load(config.effectiveDataset(), LocalDate.of(2026, 4, 6),
                LocalDate.of(2026, 11, 24)).files()) {
            if (!CanonicalJson.sha256(file.content()).equals(JsonExpected.of(file.date()))) {
                throw new IllegalStateException("input identity " + file.date());
            }
            days.put(file.date(), DayData.parse(file.date(), file.content(), base.vixLimits(), false));
        }
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(o.get("--out")), StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW))) {
            for (String line : Files.readAllLines(Path.of(o.get("--inputs")))) {
                String[] f = line.split(",", -1);
                LocalDate date = LocalDate.parse(f[0]);
                int entry = Integer.parseInt(f[1]);
                int nominal = Integer.parseInt(f[2]);
                SpreadDirection direction = f[3].equals("CALL") ? SpreadDirection.BEAR_CALL : SpreadDirection.BULL_PUT;
                double spot = f[4].isEmpty() ? Double.NaN : Double.parseDouble(f[4]);
                double vix = f[5].isEmpty() ? Double.NaN : Double.parseDouble(f[5]);
                Map<String, Object> seen = MarketView.at(days.get(date), LocalTime.ofSecondOfDay(nominal), base,
                        LocalTime.of(16, 0)).facts();
                for (var cost : selectors.entrySet()) {
                    for (String clock : List.of("trackB", "label")) {
                        LocalTime t = LocalTime.ofSecondOfDay(clock.equals("trackB") ? entry : nominal);
                        StrikeSelector.Selection s = cost.getValue().selectDetailed(direction, spot, vix, t);
                        StrikeSelector.Candidate c = s.candidate();
                        double slip = Double.parseDouble(cost.getKey());
                        out.print(String.join(",", f[0], f[1], f[3], cost.getKey(), clock, s.status().name(), s.reason(),
                                c == null ? "" : String.valueOf(c.shortStrike()),
                                c == null ? "" : String.valueOf(c.longStrike()),
                                c == null ? "" : String.valueOf(c.price()),
                                c == null ? "" : String.valueOf(Math.min(10, c.price()) - slip),
                                String.valueOf(s.universe()), String.valueOf(s.unresolved()), String.valueOf(s.inBand()),
                                text(seen.get("spx")), text(seen.get("vix"))));
                        out.print('\n');
                    }
                }
            }
        }
    }

    private static String text(Object value) {
        return value == null ? "" : value.toString();
    }

    /** The canonical-JSON hashes of the authorized inputs (the same file Phase 1 used). */
    private static final class JsonExpected {
        private static com.fasterxml.jackson.databind.JsonNode expected;

        static void check(Map<String, String> o) throws java.io.IOException {
            expected = MAPPER.readTree(Path.of(o.get("--expected")).toFile());
            if (expected.size() != 146) {
                throw new IllegalStateException("expected file count");
            }
        }

        static String of(LocalDate date) {
            return expected.path(date.toString()).asText();
        }
    }
}
