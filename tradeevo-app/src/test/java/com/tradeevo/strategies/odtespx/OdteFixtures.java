package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.time.LocalTime;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;

/** Builds small in-memory ODTE-SPX daily files for tests. */
final class OdteFixtures {

    static final LocalDate DATE = LocalDate.of(2026, 4, 2);
    static final JsonNodeFactory F = JsonNodeFactory.instance;

    private OdteFixtures() {
    }

    /** A day with GEX written at 08:00 (call wall 6100, put wall 5900, positive gamma) and no candles or points. */
    static ObjectNode day() {
        ObjectNode day = F.objectNode();
        day.put("timestamp", DATE + " 16:00 ET");
        ObjectNode md = day.putObject("market_data");
        md.putObject("spx").putArray("candles_5m");
        md.putArray("other_indexes_history");
        ObjectNode ms = day.putObject("market_summary");
        ms.put("timestamp", DATE + "T08:00:00-04:00");
        ObjectNode gex = ms.putObject("gex_data");
        gex.put("call_wall", 6100).put("put_wall", 5900).put("gamma_regime", "positive");
        day.putArray("positions");
        return day;
    }

    static ArrayNode candles(ObjectNode day) {
        return (ArrayNode) day.path("market_data").path("spx").path("candles_5m");
    }

    static ArrayNode history(ObjectNode day) {
        return (ArrayNode) day.path("market_data").path("other_indexes_history");
    }

    static void candle(ObjectNode day, String t, double o, double h, double l, double c, double vwap) {
        candles(day).addObject().put("t", t).put("o", o).put("h", h).put("l", l).put("c", c).put("v", 1000)
                .put("vwap", vwap);
    }

    static void point(ObjectNode day, String time, Double vix, Double add) {
        ObjectNode p = history(day).addObject().put("time", time);
        if (vix != null) {
            p.put("vix", vix);
        }
        if (add != null) {
            p.put("add", add);
        }
    }

    /** Flat candles every 5 minutes from {@code from} to {@code to} inclusive. */
    static void flatCandles(ObjectNode day, String from, String to, double price) {
        for (LocalTime t = LocalTime.parse(from); !t.isAfter(LocalTime.parse(to)); t = t.plusMinutes(5)) {
            candle(day, t.toString(), price, price, price, price, price);
        }
    }

    static void flatPoints(ObjectNode day, String from, String to, double vix, double add) {
        for (LocalTime t = LocalTime.parse(from); !t.isAfter(LocalTime.parse(to)); t = t.plusMinutes(5)) {
            point(day, t.toString(), vix, add);
        }
    }

    /** A full flat day: SPX 6000 from 09:35 to 16:00, VIX 20 and ADD 500 from 09:30 to 15:55. */
    static ObjectNode flatDay() {
        ObjectNode day = day();
        flatCandles(day, "09:35", "16:00", 6000);
        flatPoints(day, "09:30", "15:55", 20, 500);
        return day;
    }

    static OdteSettings settings(String json) {
        return OdteSettings.parse(AppTestSupport.json(json));
    }

    static OdteSettings defaults() {
        return settings("{'points':{}}");
    }

    static DayData parse(ObjectNode day) {
        return DayData.parse(DATE, day);
    }

    static LocalTime t(String hhmm) {
        return LocalTime.parse(hhmm);
    }
}
