package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.IntFunction;

import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution.*;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;

final class ExampleFixture implements Execution {
    static final LocalDate DATE = LocalDate.of(2000, 1, 3);
    static final CalendarDay NORMAL = new CalendarDay(DATE, Day.NORMAL);
    static final Timing TIMING = new Timing(Duration.ofMinutes(1), Duration.ofMinutes(10), Duration.ofMinutes(5));
    static final Series SERIES = new Series("SYNTHETIC_PM", DATE);
    static final Pair E1_PAIR = put(5940);
    final List<BarEvent> bars = new ArrayList<>();
    final List<Vix> vix = new ArrayList<>();
    final List<Snapshot> snapshots = new ArrayList<>();
    final List<Listing> listings = new ArrayList<>();
    final List<Order> submits = new ArrayList<>();
    final Map<Long, Report> reports = new HashMap<>();
    final List<Order> cancels = new ArrayList<>();
    final Map<Long, Report> cancelReports = new HashMap<>();
    final V001Session session;
    Settlement settlement;

    ExampleFixture() {
        this(NORMAL);
    }

    ExampleFixture(CalendarDay day) {
        session = new V001Session(day, TIMING, this);
        double[][] base = {
            {6000, 6001.5, 5997, 6000}, {6000, 6000.5, 5994, 5995},
            {5995, 5996, 5989, 5990}, {5990, 5991, 5985, 5987},
            {5987, 5995, 5986, 5994.5}, {5994.5, 5999, 5993, 5998},
            {5998, 6004, 5997, 6003}, {6003, 6003.5, 5999, 6000},
            {6000, 6000.5, 5993, 5994.5}, {5994.5, 5995.5, 5991, 5992.5},
            {5992.5, 5998, 5992, 5997.5}, {5997.5, 6001.5, 5997, 6001}
        };
        for (int i = 0; i < base.length; i++) {
            var row = base[i];
            bars.add(bar(i + 1, row[0], row[1], row[2], row[3], 30));
        }
        for (LocalTime t = t("09:30"); !t.isAfter(t("16:00")); t = t.plusMinutes(1)) {
            Instant o = NORMAL.at(t);
            vix.add(new Vix(t.isBefore(t("10:25")) ? 16 : 15.8, o, o.plusSeconds(30), true));
        }
        Set<BigDecimal> strikes = new HashSet<>();
        for (int k = 5700; k <= 6300; k += 5) strikes.add(BigDecimal.valueOf(k));
        for (OptionType type : OptionType.values()) listings.add(new Listing(SERIES, type, strikes, at("09:30")));
    }

    static Delivery bar(int index, double open, double high, double low, double close, long lag) {
        Instant end = at("09:30").plusSeconds(index * 300L);
        return new Delivery(end, end.plusSeconds(lag), open, high, low, close, true);
    }

    static V001Session.History history(ExampleFixture f) {
        return new V001Session.History(f.bars, f.vix, f.listings, f.snapshots);
    }

    V001Session.Tick to(String time) {
        var target = t(time);
        V001Session.Tick tick;
        do {
            if (session.nextDecision() == null || session.nextDecision().isAfter(target)) {
                throw new IllegalStateException("No decision at " + time);
            }
            tick = session.advance(history(this));
        } while (!tick.nominal().equals(NORMAL.at(target)));
        return tick;
    }

    void e1Prices() {
        prices("10:30", k -> k <= 5930 ? "0.75" : switch (k) {
            case 5935 -> "0.90";
            case 5940 -> "1.06";
            case 5945 -> "1.24";
            default -> "1.40";
        });
    }

    void prices(String time, IntFunction<String> pricing) {
        Instant observed = at(time);
        Instant available = observed.plusSeconds(30);
        Map<Pair, Value> pairs = new HashMap<>();
        for (int k = 5710; k <= 6300; k += 5) {
            String value = pricing.apply(k);
            if (value != null) pairs.put(put(k), new Value(bd(value), available, true));
        }
        snapshots.add(new Snapshot(observed, available, Source.MODEL, pairs, Map.of()));
    }

    void mark(String time, Pair pair, String debit) {
        Instant observed = at(time);
        Instant available = observed.plusSeconds(30);
        snapshots.add(new Snapshot(observed, available, Source.MODEL,
                Map.of(pair, new Value(bd(debit), available, true)), Map.of()));
    }

    void marks(String start, String end, Pair pair, String debit) {
        for (LocalTime t = t(start); !t.isAfter(t(end)); t = t.plusMinutes(5)) {
            mark(t.toString(), pair, debit);
        }
    }

    static Pair put(int shortStrike) {
        return new Pair(SERIES, SpreadDirection.BULL_PUT, BigDecimal.valueOf(shortStrike),
                BigDecimal.valueOf(shortStrike - Valuations.WIDTH));
    }

    static LocalTime t(String time) { return LocalTime.parse(time); }
    static Instant at(String time) { return NORMAL.at(t(time)); }
    static BigDecimal bd(String value) { return new BigDecimal(value); }

    void fill(long order, String time, String price) {
        var at = at(time);
        reports.put(order, new Report(order, Status.FILLED, at, at, bd(price), null, List.of()));
    }

    static Report report(long order, Status status, String time) {
        var at = at(time);
        return new Report(order, status, at, at, null, null, List.of());
    }

    @Override
    public void submit(Order order) { submits.add(order); }

    @Override
    public Report status(Order order, Instant cutoff) { return reports.get(order.id()); }

    @Override
    public Report cancel(Order order, Instant cutoff) {
        cancels.add(order);
        return cancelReports.get(order.id());
    }

    @Override
    public Settlement settlement(Pair pair, Instant cutoff) { return settlement; }
}
