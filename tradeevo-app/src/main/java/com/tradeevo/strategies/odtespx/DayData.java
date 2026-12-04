package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.pricing.OptionType;

/**
 * One ODTE-SPX daily file, parsed. Nothing here looks at an evaluation time; {@link MarketView} cuts the day at T.
 *
 * @param date           the trading date, or null when an evaluation request has no usable top-level timestamp
 * @param candles        5-minute candles whose o, h, l, c and vwap are all finite numbers, in file order
 * @param history        intraday points before 16:00, in file order
 * @param positions      the file's real trades
 * @param dataError      why the day cannot be evaluated (duplicate or out-of-order times), or null
 * @param positionsError why {@code positions} could not be read, or null; only real-time mode needs them
 * @param candleTimes    the time of every 5-minute candle record with a readable {@code t}, in file order, including
 *                       records left out of {@code candles} (M014 / E021: a present but incomplete 09:30 bar is not
 *                       the same as a missing one)
 */
record DayData(LocalDate date, List<Candle> candles, List<Point> history, Gex gex, List<RealPosition> positions,
        String dataError, String positionsError, List<LocalTime> candleTimes) {

    record Candle(LocalTime t, double o, double h, double l, double c, double vwap) {
    }

    /**
     * A history point; a field is null when it is absent, null or not a number.
     *
     * @param vix          the raw VIX value, kept even when rejected
     * @param vixCheck     the VIX validation result; null when the point has no VIX
     * @param vixReference the last accepted VIX this point was compared with; null for the first value of the day
     */
    record Point(LocalTime time, Double vix, Double add, VixValidation.Check vixCheck, Double vixReference) {

        Point(LocalTime time, Double vix, Double add) {
            this(time, vix, add, null, null);
        }

        Point withCheck(VixValidation.Check check, Double reference) {
            return new Point(time, vix, add, check, reference);
        }

        /** True when the point has a VIX value that passed validation. */
        boolean vixUsable() {
            return vixCheck != null && vixCheck.usable();
        }
    }

    record Gex(Double callWall, Double putWall, String regimeText, OffsetDateTime timestamp) {
        static final Gex EMPTY = new Gex(null, null, null, null);
    }

    record OpenPosition(OptionType type, double shortStrike, double longStrike, double entryPrice, int quantity,
            LocalTime entryTime) {
    }

    /** A real exit. Its time is New York time: the files' exit times carry a "Z" that does not mean UTC. */
    record Exit(LocalDate date, LocalTime time, int quantity) {
    }

    /**
     * @param quantityRemaining contracts still open in the file (0 when the status is CLOSED)
     * @param exits             the position's real exits
     */
    record RealPosition(LocalDate entryDate, LocalTime entryTime, int quantityRemaining, List<Exit> exits,
            OpenPosition position) {

        /** Contracts open at {@code t} on {@code day}: what is open now plus what was closed after {@code t}. */
        int quantityAt(LocalDate day, LocalTime t) {
            int closedLater = exits.stream()
                    .filter(e -> day == null || e.date() == null || e.date().equals(day))
                    .filter(e -> e.time().isAfter(t))
                    .mapToInt(Exit::quantity).sum();
            return quantityRemaining + closedLater;
        }
    }

    private static final LocalTime HISTORY_END = LocalTime.of(16, 0);

    /**
     * The first position open at {@code t}: entered on this day at or before {@code t}, with contracts not yet closed
     * by then. A position the file shows as closed counts as open at {@code t} when its exits come after {@code t}.
     */
    Optional<OpenPosition> openPositionAt(LocalTime t) {
        return positions.stream()
                .filter(p -> date == null || date.equals(p.entryDate()))
                .filter(p -> !p.entryTime().isAfter(t))
                .filter(p -> p.quantityAt(date, t) > 0)
                .map(p -> {
                    OpenPosition o = p.position();
                    return new OpenPosition(o.type(), o.shortStrike(), o.longStrike(), o.entryPrice(),
                            p.quantityAt(date, t), o.entryTime());
                })
                .findFirst();
    }

    /** Parses with the default VIX limits. */
    static DayData parse(LocalDate date, JsonNode content) {
        return parse(date, content, VixValidation.Limits.DEFAULT);
    }

    /** Parses the file, positions included (real time), and validates every VIX point once ({@link VixValidation}). */
    static DayData parse(LocalDate date, JsonNode content, VixValidation.Limits vixLimits) {
        return parse(date, content, vixLimits, true);
    }

    /**
     * Parses the file and validates every VIX point once. With {@code readPositions} false (the backtest, which ignores
     * real trades) {@code positions} is not read at all: the list is empty and there is no positions error.
     */
    static DayData parse(LocalDate date, JsonNode content, VixValidation.Limits vixLimits, boolean readPositions) {
        if (date == null) {
            date = topLevelDate(content);
        }
        List<String> errors = new ArrayList<>();
        JsonNode md = content.path("market_data");
        List<Candle> candles = new ArrayList<>();
        List<LocalTime> candleTimes = new ArrayList<>();
        LocalTime previous = null;
        JsonNode rawCandles = md.path("spx").path("candles_5m");
        for (int i = 0; i < rawCandles.size(); i++) {
            JsonNode c = rawCandles.get(i);
            LocalTime t = time(c.path("t"));
            if (t == null) {
                errors.add("candles_5m[" + i + "].t: must be HH:mm");
                continue;
            }
            if (previous != null && !t.isAfter(previous)) {
                errors.add("candles_5m: duplicate or out-of-order t at index " + i + " (" + t + ")");
            }
            previous = t;
            candleTimes.add(t);
            Double o = num(c, "o"), h = num(c, "h"), l = num(c, "l"), cl = num(c, "c"), vwap = num(c, "vwap");
            if (o != null && h != null && l != null && cl != null && vwap != null) {
                candles.add(new Candle(t, o, h, l, cl, vwap));
            }
        }
        List<Point> history = new ArrayList<>();
        previous = null;
        JsonNode rawHistory = md.path("other_indexes_history");
        for (int i = 0; i < rawHistory.size(); i++) {
            JsonNode p = rawHistory.get(i);
            LocalTime t = time(p.path("time"));
            if (t == null) {
                errors.add("other_indexes_history[" + i + "].time: must be HH:mm");
                continue;
            }
            if (!t.isBefore(HISTORY_END)) {
                continue;
            }
            if (previous != null && !t.isAfter(previous)) {
                errors.add("other_indexes_history: duplicate or out-of-order time at index " + i + " (" + t + ")");
            }
            previous = t;
            history.add(new Point(t, num(p, "vix"), num(p, "add")));
        }
        List<String> positionErrors = new ArrayList<>();
        List<RealPosition> positions = readPositions ? positions(content.path("positions"), positionErrors)
                : List.of();
        return new DayData(date, List.copyOf(candles), VixValidation.apply(history, vixLimits),
                gex(content.get("market_summary")),
                positions, errors.isEmpty() ? null : errors.get(0),
                positionErrors.isEmpty() ? null : positionErrors.get(0), List.copyOf(candleTimes));
    }

    private static LocalDate topLevelDate(JsonNode content) {
        String ts = content.path("timestamp").asText("");
        if (ts.length() < 10) {
            return null;
        }
        try {
            return LocalDate.parse(ts.substring(0, 10));
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static Gex gex(JsonNode summary) {
        if (summary == null || !summary.isObject()) {
            return Gex.EMPTY;
        }
        JsonNode g = summary.path("gex_data");
        if (!g.isObject()) {
            return Gex.EMPTY;
        }
        OffsetDateTime timestamp = null;
        try {
            if (summary.path("timestamp").isTextual()) {
                timestamp = OffsetDateTime.parse(summary.get("timestamp").asText());
            }
        } catch (DateTimeParseException e) {
            // no usable timestamp: the GEX is treated as missing
        }
        JsonNode regime = g.path("gamma_regime");
        return new Gex(num(g, "call_wall"), num(g, "put_wall"), regime.isTextual() ? regime.asText() : null, timestamp);
    }

    private static List<RealPosition> positions(JsonNode raw, List<String> errors) {
        List<RealPosition> out = new ArrayList<>();
        if (raw.isMissingNode() || raw.isNull()) {
            return out; // no positions: no open position
        }
        if (!raw.isArray()) {
            errors.add("positions: must be an array");
            return out;
        }
        for (int i = 0; i < raw.size(); i++) {
            JsonNode p = raw.get(i);
            String at = "positions[" + i + "]";
            OptionType type;
            try {
                type = OptionType.valueOf(p.path("optionType").asText());
            } catch (IllegalArgumentException e) {
                errors.add(at + ".optionType: must be CALL or PUT");
                continue;
            }
            String[] strikes = p.path("strike").asText("").split("/");
            double a, b;
            try {
                if (strikes.length != 2) {
                    throw new NumberFormatException();
                }
                a = Double.parseDouble(strikes[0].trim());
                b = Double.parseDouble(strikes[1].trim());
                if (!(a > 0) || !(b > 0) || a == b || !Double.isFinite(a) || !Double.isFinite(b)) {
                    throw new NumberFormatException();
                }
            } catch (NumberFormatException e) {
                errors.add(at + ".strike: must be two different positive strikes like 6590/6600, was '"
                        + p.path("strike").asText("") + "'");
                continue;
            }
            LocalDateTime entry;
            try {
                String s = p.path("entryTime").asText("");
                entry = LocalDateTime.parse(s.length() > 16 ? s.substring(0, 16) : s);
            } catch (DateTimeParseException e) {
                errors.add(at + ".entryTime: must be yyyy-MM-ddTHH:mm");
                continue;
            }
            Double entryPrice = num(p, "entryPrice");
            if (entryPrice == null) {
                errors.add(at + ".entryPrice: must be a number");
                continue;
            }
            double shortStrike = type == OptionType.CALL ? Math.min(a, b) : Math.max(a, b);
            double longStrike = type == OptionType.CALL ? Math.max(a, b) : Math.min(a, b);
            int quantity = "CLOSED".equals(p.path("status").asText()) ? 0 : Math.max(0, p.path("quantityRemaining").asInt(0));
            List<Exit> exits = new ArrayList<>();
            JsonNode rawExits = p.path("exits");
            boolean badExit = false;
            for (int j = 0; j < rawExits.size() && !badExit; j++) {
                JsonNode e = rawExits.get(j);
                String s = e.path("exitTime").asText("");
                try {
                    LocalDateTime when = LocalDateTime.parse(s.length() > 16 ? s.substring(0, 16) : s);
                    exits.add(new Exit(when.toLocalDate(), when.toLocalTime(), Math.max(0, e.path("exitQuantity").asInt(0))));
                } catch (DateTimeParseException ex) {
                    errors.add(at + ".exits[" + j + "].exitTime: must be yyyy-MM-ddTHH:mm, was '" + s + "'");
                    badExit = true;
                }
            }
            if (badExit) {
                continue;
            }
            out.add(new RealPosition(entry.toLocalDate(), entry.toLocalTime(), quantity, List.copyOf(exits),
                    new OpenPosition(type, shortStrike, longStrike, entryPrice, quantity, entry.toLocalTime())));
        }
        return List.copyOf(out);
    }

    /** {@code HH:mm} or {@code HH:mm:ss}; also accepts a one-digit hour and a full-width colon, which occur in the files. */
    private static LocalTime time(JsonNode node) {
        if (!node.isTextual()) {
            return null;
        }
        String s = node.asText().trim().replace('：', ':');
        if (s.length() > 1 && s.charAt(1) == ':') {
            s = "0" + s;
        }
        try {
            return LocalTime.parse(s);
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static Double num(JsonNode node, String field) {
        JsonNode v = node.get(field);
        return v != null && v.isNumber() && Double.isFinite(v.doubleValue()) ? v.doubleValue() : null;
    }
}
