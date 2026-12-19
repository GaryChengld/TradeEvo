package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.EntryEvaluation;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.PressureEvidence.*;

import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;

public final class TradingDecisions {
    public static final BigDecimal CREDIT_CAP = new BigDecimal("1.50");
    public static final BigDecimal HARVEST_FEE = new BigDecimal("0.03");
    private static final BigDecimal FOUR = new BigDecimal("4.0");
    private static final BigDecimal RHO = new BigDecimal("0.30");
    public enum LineType { VWAP, SESSION_EXTREME, ATTEMPT, PREV_HIGH, PREV_LOW, PREV_CLOSE }
    public record Line(double price, LineType type) {}
    public record EntryReference(Pair pair, double spot, double vix, double cushion, Line line,
                                 double buffer, State state, String valuationIdentity) {}
    public record SideEntry(SpreadDirection side, int step, String reason, List<Candidate> candidates,
                            Pair selected, Double cushion, EntryReference entry) {
        public SideEntry { candidates = List.copyOf(candidates); }
    }
    public record Entry(String reason, List<SideEntry> sides, EntryReference selected, String valuationIdentity) {
        public Entry { sides = List.copyOf(sides); }
    }
    public enum ExitReason { EXIT_SURVIVAL_CAP, EXIT_DATA_GAP, EXIT_DEEP_BREAK, EXIT_DETERIORATION,
        EXIT_HARVEST, EXIT_TIME, EXIT_LATE_DATA }
    public record ExitCheck(ExitReason reason, List<ExitReason> fired, String deterioration, boolean hold,
                            boolean dataConservative, boolean markUnavailable, Double cushion, Double lateCushion,
                            BigDecimal debit, String valuationIdentity, BigDecimal harvestNumerator, int harvestDenominator) {
        public ExitCheck { fired = List.copyOf(fired); }
    }
    private TradingDecisions() {}

    public static double remainingSigma(double spot, double vix, int slot) {
        return com.tradeevo.market.SessionRuler.remainingFromAnnualPoints(spot * (vix / 100),78 - slot);
    }

    public static Entry enter(Variant variant, LocalDate date, int f, int n, Instant cutoff,
                              List<BarCheck> bars, Vix current, Double activity,
                              Map<SpreadDirection, SideView> sides, Map<SpreadDirection, SideView> previous,
                              List<Listing> listings, Supplier<Snapshot> valuation, List<Vwap.Value> vwaps, PriorLevels prior) {
        List<BarCheck> observed = bars.subList(f-1,n);
        if (observed.stream().anyMatch(b -> b.status() == BarStatus.INVALID || b.status() == BarStatus.MISSING))
            return new Entry("NO_TRADE_DATA_GAP",List.of(),null,null);
        if (observed.stream().anyMatch(b -> b.status() == BarStatus.PENDING))
            return new Entry("WAIT_BAR_PENDING",List.of(),null,null);
        if (current == null) return new Entry("WAIT_VIX_STALE",List.of(),null,null);
        if (activity > 1.50) return new Entry("WAIT_ACTIVITY",List.of(),null,null);

        double spot = close(bars,n);
        double sigma = remainingSigma(spot,current.value(),n);
        class AsOf implements Supplier<Snapshot> {
            private boolean requested;
            private Snapshot snapshot;
            @Override public Snapshot get() {
                if (!requested) { snapshot = valuation.get(); requested = true; }
                return snapshot;
            }
        }
        AsOf asOf = new AsOf();
        List<SideEntry> checks = new ArrayList<>();
        for (SpreadDirection side : SpreadDirection.values()) {
            SideView view = sides.get(side);
            if (!view.state().favorable()) {
                checks.add(new SideEntry(side,5,"WAIT_STATE(" + view.state() + ")",List.of(),null,null,null));
                continue;
            }
            if (previous == null || !previous.get(side).state().favorable()) {
                checks.add(new SideEntry(side,6,"WAIT_PERSISTENCE",List.of(),null,null,null));
                continue;
            }
            checks.add(contract(variant,date,side,view,spot,current.value(),sigma,f,n,cutoff,bars,listings,asOf,vwaps,prior));
        }
        List<EntryReference> passed = checks.stream().filter(c -> c.entry() != null).map(SideEntry::entry).toList();
        String snapshotId = asOf.snapshot == null ? null : asOf.snapshot.identity();
        if (passed.isEmpty()) {
            int step = checks.stream().mapToInt(SideEntry::step).max().orElseThrow();
            String reason = String.join(" / ", checks.stream().filter(c -> c.step() == step).map(SideEntry::reason).toList());
            return new Entry(reason,checks,null,snapshotId);
        }
        EntryReference selected = passed.getFirst();
        if (passed.size() == 2) {
            EntryReference other = passed.getLast();
            if (selected.state() != other.state()) {
                if (other.state() == State.DEFICIT) selected = other;
            } else if (Math.abs(selected.buffer() - other.buffer()) >= 0.25) {
                if (other.buffer() > selected.buffer()) selected = other;
            } else return new Entry("WAIT_SIDE_TIE",checks,null,snapshotId);
        }
        return new Entry(selected.pair().side() == SpreadDirection.BULL_PUT ? "ENTER_PCS" : "ENTER_CCS",
                checks,selected,snapshotId);
    }

    private static SideEntry contract(Variant variant, LocalDate date, SpreadDirection side, SideView view,
                                      double spot, double vix, double sigma, int f, int n, Instant cutoff,
                                      List<BarCheck> bars, List<Listing> listings, Supplier<Snapshot> valuation,
                                      List<Vwap.Value> vwaps, PriorLevels prior) {
        Listing listing = EntryEvaluation.listingAt(listings,side,date,cutoff);
        if (listing == null) return failure(side,"WAIT_NO_VALUATION",List.of(),null,null);
        List<Pair> pairs = Valuations.candidatePairs(listing,side,spot,sigma);
        if (pairs.isEmpty()) return failure(side,"NO_CONTRACT(EMPTY)",List.of(),null,null);
        Snapshot snapshot = valuation.get();
        List<Candidate> candidates = pairs.stream().map(p -> new Candidate(p,
                snapshot == null ? null : snapshot.mark(p), null)).toList();
        if (candidates.stream().anyMatch(c -> c.mark() == null))
            return failure(side,"WAIT_NO_VALUATION",candidates,null,null);
        Candidate selected = candidates.stream().filter(c -> c.mark().points().compareTo(Valuations.MIN_CREDIT) >= 0)
                .max(Comparator.comparingDouble(c -> side.distance(spot,c.pair().shortStrike().doubleValue()))).orElse(null);
        if (selected == null) return failure(side,"NO_CONTRACT(FLOOR)",candidates,null,null);
        Pair pair = selected.pair();
        if (selected.mark().points().compareTo(CREDIT_CAP) > 0)
            return failure(side,"NO_CONTRACT(CAP)",candidates,pair,null);
        double strike = pair.shortStrike().doubleValue();
        double c0 = side.distance(spot,strike) / sigma;
        if (c0 <= 0.40) return failure(side,"NO_CONTRACT(PLACEMENT)",candidates,pair,c0);
        int sign = sign(side);
        Extreme range = extreme(bars,f,n,sign,false);
        List<Line> possible = new ArrayList<>();
        if (variant.participation()) addLine(possible,vwaps.get(n-1).value(),LineType.VWAP);
        if (range.slot() <= n - 3) addLine(possible,range.price(),LineType.SESSION_EXTREME);
        if (view.state() == State.DEFICIT) addLine(possible,view.attempt().extreme(),LineType.ATTEMPT);
        addLine(possible,prior.high(),LineType.PREV_HIGH);
        addLine(possible,prior.low(),LineType.PREV_LOW);
        addLine(possible,prior.close(),LineType.PREV_CLOSE);
        Line line = possible.stream().filter(l -> sign * (l.price() - spot) > 0
                && sign * (strike - l.price()) > 0 && sign * (strike - l.price()) / sigma > 0.70)
                .min(Comparator.comparingDouble(l -> Math.abs(l.price() - spot))).orElse(null);
        double buffer = sign * (strike - range.price()) / sigma;
        return new SideEntry(side,8,"PASS",candidates,pair,c0,
                new EntryReference(pair,spot,vix,c0,line,buffer,view.state(),snapshot.identity()));
    }
    private static void addLine(List<Line> lines, Double value, LineType type) {
        if (value != null) lines.add(new Line(value,type));
    }
    private static SideEntry failure(SpreadDirection side,String reason,List<Candidate> candidates,Pair pair,Double c) {
        return new SideEntry(side,7,reason,candidates,pair,c,null);
    }

    public static boolean dataGap(List<BarCheck> bars) {
        int lastValid = bars.size();
        while (lastValid > 0 && !valid(bars,lastValid)) lastValid--;
        return terminalPairAfter(bars,lastValid);
    }
    private static boolean terminalPairAfter(List<BarCheck> bars, int lastValid) {
        int count = 0;
        for (int i = lastValid; i < bars.size(); i++) {
            BarStatus status = bars.get(i).status();
            count = status == BarStatus.INVALID || status == BarStatus.MISSING ? count + 1 : 0;
            if (count >= 2) return true;
        }
        return false;
    }

    public static ExitCheck exit(int slot, EntryReference entry, BigDecimal credit, List<BarCheck> bars,
                                 SideView view, Double activity, List<Volatility> lateWarnings,
                                 Snapshot snapshot, boolean lateHold) {
        Mark mark = snapshot == null ? null : snapshot.mark(entry.pair());
        BigDecimal debit = mark == null ? null : mark.points();
        List<ExitReason> fired = new ArrayList<>();
        if (debit != null && debit.compareTo(credit.multiply(FOUR)) >= 0)
            fired.add(ExitReason.EXIT_SURVIVAL_CAP);
        boolean evaluable = valid(bars,slot);
        Double spot = evaluable ? close(bars,slot) : null;
        Double c = evaluable ? entry.pair().side().distance(spot,entry.pair().shortStrike().doubleValue())
                / remainingSigma(entry.spot(),entry.vix(),slot) : null;
        boolean conservative = false;
        String deterioration = null;
        boolean hold = false;
        Double lateCushion = null;
        BigDecimal numerator = null;
        int denominator = 1;
        if (lateHold) {
            if (!evaluable) fired.add(ExitReason.EXIT_LATE_DATA);
            else if (c <= 0.40) fired.add(ExitReason.EXIT_DEEP_BREAK);
        } else {
            if (dataGap(bars)) fired.add(ExitReason.EXIT_DATA_GAP);
            if (evaluable) {
                if (c <= 0.40) fired.add(ExitReason.EXIT_DEEP_BREAK);
                boolean beyond = entry.line() != null
                        && sign(entry.pair().side()) * (spot - entry.line().price()) > 0;
                if (view.state().building() || activity > 1.50) {
                    if (c <= 0.70) deterioration = "CUSHION";
                    else if (beyond) deterioration = "STRUCTURE";
                    if (deterioration != null) fired.add(ExitReason.EXIT_DETERIORATION);
                }
                BigDecimal baseNumerator = credit.multiply(RHO).multiply(BigDecimal.valueOf(Math.min(120, (78-slot)*5)));
                numerator = view.state().favorable() ? baseNumerator : credit.multiply(RHO);
                denominator = view.state().favorable() ? 120 : 1;
                if (debit != null && debit.compareTo(HARVEST_FEE) >= 0
                        && debit.multiply(BigDecimal.valueOf(denominator)).compareTo(numerator) <= 0)
                    fired.add(ExitReason.EXIT_HARVEST);
                if (slot == 75 && fired.isEmpty()) {
                    Vix current = view.volatility().current();
                    if (current != null) lateCushion = c * entry.vix() / Math.max(entry.vix(),current.value());
                    hold = current != null && view.volatility().state() != Volatility.U && view.state().favorable()
                            && lateCushion >= 2 && !beyond && lateWarnings.stream().noneMatch(w -> w == Volatility.Y);
                }
            }
            if (slot == 75 && fired.isEmpty() && !hold) fired.add(ExitReason.EXIT_TIME);
        }
        ExitReason reason = fired.isEmpty() ? null : fired.getFirst();
        if (reason != null) {
            conservative = reason == ExitReason.EXIT_DATA_GAP || reason == ExitReason.EXIT_LATE_DATA
                    || (reason == ExitReason.EXIT_DETERIORATION && view.state() == State.BUILDING_CONSERVATIVE && activity <= 1.50)
                    || (reason == ExitReason.EXIT_HARVEST && debit.multiply(BigDecimal.valueOf(120)).compareTo(
                    credit.multiply(RHO).multiply(BigDecimal.valueOf(Math.min(120,(78-slot)*5)))) > 0
                    && (view.state() == State.CONFLICTED_DATA || view.state() == State.BUILDING_CONSERVATIVE));
        }
        return new ExitCheck(reason,fired,deterioration,hold && reason == null,conservative,debit == null,c,
                lateCushion,debit,snapshot == null ? null : snapshot.identity(),numerator,denominator);
    }
}
