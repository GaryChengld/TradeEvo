package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.tradeevo.strategies.odtespx.DayData.Candle;
import com.tradeevo.strategies.odtespx.DayData.Gex;
import com.tradeevo.strategies.odtespx.DayData.Point;

/**
 * A day cut at evaluation time T (design §4.2): only candles with {@code t <= T - 5 min}, history points with
 * {@code time <= T}, and GEX written on the day at or before T. Computes the §6 facts and the data quality.
 */
final class MarketView {

    static final ZoneId NEW_YORK = ZoneId.of("America/New_York");
    private static final LocalTime OPEN = LocalTime.of(9, 30);
    static final int CANDLE_DELAY_MINUTES = 5;

    private final DayData day;
    private final LocalTime t;
    private final List<Candle> candles;
    private final List<Point> points;
    private final DataPoint spx;
    private final DataPoint vix;
    /** The latest rejected VIX point newer than the one used, or null: the step is using an earlier value. */
    private final Point vixRejectedAfterSource;
    private final DataPoint add;
    private final boolean gexUsable;
    private final Quality walls;
    private final Map<String, Object> facts = new LinkedHashMap<>();
    private DiagnosticFacts.Result diagnostics;

    private MarketView(DayData day, LocalTime t, OdteSettings s, LocalTime close) {
        this.day = day;
        this.t = t;
        LocalTime candleCutoff = t.minusMinutes(CANDLE_DELAY_MINUTES);
        this.candles = t.isBefore(LocalTime.MIN.plusMinutes(CANDLE_DELAY_MINUTES)) ? List.of()
                : day.candles().stream().filter(c -> !c.t().isAfter(candleCutoff)).toList();
        this.points = day.history().stream().filter(p -> !p.time().isAfter(t)).toList();
        this.spx = candles.isEmpty() ? DataPoint.MISSING
                : status(candles.getLast().c(), candles.getLast().t(), s.maxSpxAgeMinutes(), true);
        this.vix = latestVix(s.maxVixAgeMinutes());
        this.vixRejectedAfterSource = rejectedAfter(vix.sourceTime());
        this.add = latestAdd(s.maxAddAgeMinutes());
        Gex gex = day.gex();
        this.gexUsable = gex.timestamp() != null && day.date() != null && published(gex);
        this.walls = gexUsable && gex.callWall() != null && gex.putWall() != null ? Quality.VALID : Quality.MISSING;
        computeFacts(close);
    }

    static MarketView at(DayData day, LocalTime t, OdteSettings s, LocalTime close) {
        return new MarketView(day, t, s, close);
    }

    private boolean published(Gex gex) {
        ZonedDateTime local = gex.timestamp().atZoneSameInstant(NEW_YORK);
        return local.toLocalDate().equals(day.date()) && !local.toLocalTime().isAfter(t);
    }

    /**
     * The latest validated VIX at or before T. Rejected points are skipped (E001), and the value used keeps its own
     * time, so it turns STALE when it gets older than {@code maxAge}.
     */
    private DataPoint latestVix(int maxAge) {
        for (int i = points.size() - 1; i >= 0; i--) {
            if (points.get(i).vixUsable()) {
                return status(points.get(i).vix(), points.get(i).time(), maxAge, true);
            }
        }
        return DataPoint.MISSING;
    }

    private Point rejectedAfter(LocalTime source) {
        for (int i = points.size() - 1; i >= 0; i--) {
            Point p = points.get(i);
            if (source != null && !p.time().isAfter(source)) {
                return null;
            }
            if (p.vix() != null && !p.vixUsable()) {
                return p;
            }
        }
        return null;
    }

    private DataPoint latestAdd(int maxAge) {
        for (int i = points.size() - 1; i >= 0; i--) {
            Double v = points.get(i).add();
            if (v != null) {
                return status(v, points.get(i).time(), maxAge, false);
            }
        }
        return DataPoint.MISSING;
    }

    private DataPoint status(double value, LocalTime source, int maxAge, boolean mustBePositive) {
        if (mustBePositive && value <= 0) {
            return new DataPoint(Quality.INVALID, value, source);
        }
        return new DataPoint(age(source) > maxAge ? Quality.STALE : Quality.VALID, value, source);
    }

    private long age(LocalTime source) {
        return Duration.between(source, t).toMinutes();
    }

    private void computeFacts(LocalTime close) {
        facts.put("time", t.format(OdteSettings.HH_MM));
        facts.put("minutesToClose", (double) Math.max(0, Duration.between(t, close).toMinutes()));
        // The first validated point at or after the open, with its own time. It is never rewritten later in the day,
        // even when the VIX reference moves to a new level (E001).
        Point opening = points.stream().filter(p -> !p.time().isBefore(OPEN) && p.vixUsable()).findFirst()
                .orElse(null);
        Double vixOpen = opening == null ? null : opening.vix();
        if (opening != null) {
            facts.put("vixOpen", vixOpen);
            facts.put("vixOpenTime", opening.time().format(OdteSettings.HH_MM));
        }
        if (spx.valid()) {
            Candle last = candles.getLast();
            double price = last.c();
            double open = candles.getFirst().o();
            facts.put("spx", price);
            facts.put("spxOpen", open);
            facts.put("vwap", last.vwap());
            if (last.vwap() > 0) {
                facts.put("spxVsVwapPct", (price - last.vwap()) / last.vwap() * 100);
            }
            if (open > 0) {
                facts.put("changeFromOpenPct", (price - open) / open * 100);
            }
            Candle ref = null;
            for (Candle c : candles) {
                if (!c.t().isAfter(last.t().minusMinutes(30))) {
                    ref = c;
                }
            }
            if (ref != null && ref.c() > 0) {
                facts.put("change30mPct", (price - ref.c()) / ref.c() * 100);
            }
            Candle high = candles.getFirst();
            Candle low = candles.getFirst();
            for (Candle c : candles) {
                if (c.h() > high.h()) {
                    high = c;
                }
                if (c.l() < low.l()) {
                    low = c;
                }
            }
            facts.put("dayHigh", high.h());
            facts.put("dayLow", low.l());
            facts.put("minutesSinceHigh", (double) Duration.between(high.t(), last.t()).toMinutes());
            facts.put("minutesSinceLow", (double) Duration.between(low.t(), last.t()).toMinutes());
            if (vixOpen != null && open > 0) {
                double em = open * vixOpen / 100 * Math.sqrt(390.0 / (252 * 390));
                facts.put("emDay", em);
                facts.put("rallyFromLowEm", (price - low.l()) / em);
                facts.put("dropFromHighEm", (high.h() - price) / em);
            }
        }
        if (vix.valid()) {
            facts.put("vix", vix.value());
            if (vixOpen != null) {
                facts.put("vixChange", vix.value() - vixOpen);
            }
        }
        if (add.valid()) {
            facts.put("add", add.value());
            Double ref = null;
            for (Point p : points) {
                if (p.add() != null && !p.time().isAfter(add.sourceTime().minusMinutes(30))) {
                    ref = p.add();
                }
            }
            if (ref != null) {
                facts.put("addChange30m", add.value() - ref);
            }
        }
        Gex gex = day.gex();
        if (walls == Quality.VALID) {
            facts.put("callWall", gex.callWall());
            facts.put("putWall", gex.putWall());
            if (spx.valid()) {
                facts.put("distCallWallPts", gex.callWall() - spx.value());
                facts.put("distPutWallPts", spx.value() - gex.putWall());
            }
        }
        if (gexUsable) {
            String regime = GammaRegime.normalize(gex.regimeText());
            if (regime != null) {
                facts.put("gammaRegime", regime);
            }
        }
        diagnostics = DiagnosticFacts.compute(t, candles, points, spx, vix, add, (Double) facts.get("emDay"));
        facts.putAll(diagnostics.facts());
    }

    /** Minutes between the current observation and its lookback reference, per diagnostic fact present. */
    Map<String, Long> lookbackMinutes() {
        return new LinkedHashMap<>(diagnostics.lookbackMinutes());
    }

    /** Diagnostic facts that cannot be computed yet because the history is too short. */
    Set<String> notYetAvailable() {
        return new LinkedHashSet<>(diagnostics.notYetAvailable());
    }

    LocalTime time() {
        return t;
    }

    DayData day() {
        return day;
    }

    DataPoint spx() {
        return spx;
    }

    DataPoint vix() {
        return vix;
    }

    DataPoint add() {
        return add;
    }

    /** True when the latest VIX point at or before T was rejected, so an earlier value (or none) is used. */
    boolean usingEarlierVix() {
        return vixRejectedAfterSource != null;
    }

    Quality walls() {
        return walls;
    }

    Double callWall() {
        return walls == Quality.VALID ? day.gex().callWall() : null;
    }

    Double putWall() {
        return walls == Quality.VALID ? day.gex().putWall() : null;
    }

    List<Candle> usableCandles() {
        return candles;
    }

    /** The §6 facts known from the data alone; strike, credit and wall-comparison facts are added by the evaluator. */
    Map<String, Object> facts() {
        return new LinkedHashMap<>(facts);
    }

    boolean requiredForEntryValid() {
        return spx.valid() && vix.valid() && add.valid() && walls == Quality.VALID;
    }

    /** Status and age in minutes of each required input, in a fixed order: spx, vix, add, walls. */
    Map<String, Object> qualityReport() {
        Map<String, Object> report = new LinkedHashMap<>();
        report.put("spx", item(spx));
        Map<String, Object> vixItem = item(vix);
        if (vixRejectedAfterSource != null) {
            vixItem.put("rejected", Map.of("time", vixRejectedAfterSource.time().format(OdteSettings.HH_MM),
                    "value", vixRejectedAfterSource.vix(), "reason", vixRejectedAfterSource.vixCheck().name()));
        }
        report.put("vix", vixItem);
        report.put("add", item(add));
        report.put("walls", Map.of("status", walls.name()));
        return report;
    }

    /** Items that are not VALID, as {@code name=STATUS}, for reasons. Empty when everything is VALID. */
    String insufficient(boolean entry) {
        StringBuilder sb = new StringBuilder();
        append(sb, "spx", spx.status());
        append(sb, "vix", vix.status());
        if (entry) {
            append(sb, "add", add.status());
            append(sb, "walls", walls);
        }
        return sb.toString();
    }

    private static void append(StringBuilder sb, String name, Quality q) {
        if (q != Quality.VALID) {
            sb.append(sb.isEmpty() ? "" : ",").append(name).append('=').append(q);
        }
    }

    private Map<String, Object> item(DataPoint p) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("status", p.status().name());
        if (p.sourceTime() != null) {
            m.put("ageMinutes", age(p.sourceTime()));
        }
        return m;
    }
}
