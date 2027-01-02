package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.market.MarketStructure;
import com.tradeevo.market.Ohlc;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.AddView;
import com.tradeevo.strategies.spxv002.V002Inputs.*;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;

/** Price, participation, volatility and attempt state at one causal cutoff. */
public final class PressureEvidence {
    public enum Price { P, B, A_UNRESOLVED, A_CONTRADICTED, NONE }
    public enum Volatility { Y, N, U }
    public enum Add { MISSING, INSUFFICIENT, CONFIRMATION, DIVERGENCE, UNMATCHED, NEUTRAL;
        public boolean missing() { return this == MISSING || this == INSUFFICIENT || this == UNMATCHED; }
    }
    public enum State {
        CONFLICTED_DATA, BUILDING_OBSERVED, BUILDING_CONSERVATIVE, CONFLICTED_ATTEMPT,
        CONFLICTED_LEADING, CONFLICTED_UNRESOLVED, DEFICIT, QUIET;
        public boolean favorable() { return this == DEFICIT || this == QUIET; }
        public boolean building() { return this == BUILDING_OBSERVED || this == BUILDING_CONSERVATIVE; }
    }
    public enum Flag { REVERSAL, ADD_DIV, VWAP_RECLAIM }
    public record EvidenceFlag(Flag type, int occurrence) {}
    public record Attempt(long id, int openSlot, int start, int lastActive, double extreme, int extremeSlot,
                          List<EvidenceFlag> flags, boolean active) {
        public Attempt { flags = List.copyOf(flags); }
    }
    public record Displacement(int referenceSlot, Double z,Integer elapsedSlots) {
        public Displacement(int referenceSlot,Double z) { this(referenceSlot,z,null); }
    }
    public record AddComparison(int slot,Sample sample,BigDecimal priorExtreme,Boolean newExtreme,String disposition) {}
    public record AddSummary(Add outcome, List<Integer> priceNew,Boolean feedPresent,Sample alignedCurrent,
                             List<AddComparison> comparisons) {
        public AddSummary { priceNew = List.copyOf(priceNew); comparisons = List.copyOf(comparisons); }
        public AddSummary(Add outcome,List<Integer> priceNew) { this(outcome,priceNew,null,null,List.of()); }
    }
    public record VixConflict(String window, Instant label, Instant cutoff) {}
    public record VixWindow(String name,Instant start,Instant end,Instant cutoff,Vix selected,List<Vix> visible,
                            List<VixConflict> conflicts) {
        public VixWindow { visible = List.copyOf(visible); conflicts = List.copyOf(conflicts); }
    }
    public record VixSummary(Volatility state, Vix current, Vix reference, Instant referenceTime,
                             Double deltaV, Double deltaS, List<VixConflict> conflicts,List<VixWindow> windows) {
        public VixSummary { conflicts = List.copyOf(conflicts); windows = List.copyOf(windows); }
        public VixSummary(Volatility state,Vix current,Vix reference,Instant referenceTime,Double deltaV,Double deltaS,
                          List<VixConflict> conflicts) { this(state,current,reference,referenceTime,deltaV,deltaS,conflicts,List.of()); }
        public VixSummary(Volatility state,Vix current,Vix reference,Instant referenceTime,Double deltaV,Double deltaS) {
            this(state,current,reference,referenceTime,deltaV,deltaS,List.of());
        }
    }
    public record Classification(int row, State state, List<String> reasons) {
        public Classification { reasons = List.copyOf(reasons); }
    }
    public record ReclaimComparison(int slot,Double close,Vwap.Value vwap,String disposition) {}
    public record SideDiagnostics(Attempt before,Boolean burstZ3,Boolean burstPreviousExtreme,Boolean burstCurrentExtreme,
                                  Boolean persistentZ6,Boolean persistentZ12,Double reversalDistance,
                                  List<ReclaimComparison> reclaimComparisons,String disposition) {
        public SideDiagnostics { reclaimComparisons = List.copyOf(reclaimComparisons); }
    }
    public record SideView(SpreadDirection side, boolean evaluable, Price price, VixSummary volatility,
                           AddSummary add, State state, Classification classification, Attempt attempt, Displacement z3, Displacement z6,
                           Displacement z12, boolean burst, boolean persistent, List<String> events,SideDiagnostics diagnostics) {
        public SideView { events = List.copyOf(events); }
        public SideView(SpreadDirection side,boolean evaluable,Price price,VixSummary volatility,
                        AddSummary add,State state,Classification classification,Attempt attempt,Displacement z3,
                        Displacement z6,Displacement z12,boolean burst,boolean persistent,List<String> events) {
            this(side,evaluable,price,volatility,add,state,classification,attempt,z3,z6,z12,burst,persistent,events,null);
        }
    }
    public record Extreme(double price, int slot) {}
    private final Variant variant;
    private final Map<SpreadDirection, Attempt> attempts = new EnumMap<>(SpreadDirection.class);
    private final Map<SpreadDirection, Boolean> previousEvaluable = new EnumMap<>(SpreadDirection.class);
    private long nextId;

    private final boolean keepWindows;

    public PressureEvidence(Variant variant) { this(variant,true); }

    PressureEvidence(Variant variant,boolean keepWindows) {
        this.variant = variant;
        this.keepWindows = keepWindows;
    }

    /** Controlled source-verification seam for frozen component examples with supplied prior attempts. */
    static PressureEvidence withSuppliedAttempt(Variant variant,SpreadDirection side,Attempt attempt,boolean precedingEvaluable) {
        var evidence=new PressureEvidence(variant);
        evidence.attempts.put(side,attempt);
        evidence.previousEvaluable.put(side,precedingEvaluable);
        evidence.nextId=attempt.id();
        return evidence;
    }

    public static int sign(SpreadDirection side) { return side == SpreadDirection.BULL_PUT ? -1 : 1; }
    public static boolean valid(List<BarCheck> bars, int slot) {
        return slot > 0 && slot <= bars.size() && bars.get(slot - 1).status() == BarStatus.VALID;
    }
    public static double close(List<BarCheck> bars, int slot) { return bars.get(slot - 1).firstDelivery().close(); }
    public static double adverse(List<BarCheck> bars, int slot, int sign) {
        var delivery = bars.get(slot - 1).firstDelivery();
        return sign < 0 ? delivery.low() : delivery.high();
    }
    public static Extreme extreme(List<BarCheck> bars, int start, int finish, int sign, boolean closes) {
        Extreme chosen = null;
        for (int j = start; j <= finish; j++) {
            if (!valid(bars, j)) continue;
            double value = closes ? close(bars, j) : adverse(bars, j, sign);
            if (chosen == null || sign * (value - chosen.price()) > 0) chosen = new Extreme(value, j);
        }
        return chosen;
    }
    public static Displacement displacement(List<BarCheck> bars, int f, int n, int window, int sign, double ruler) {
        for (int m = Math.max(n - window, f); m >= f; m--) {
            if (valid(bars, m)) return new Displacement(m, n == m ? null
                    : sign * (close(bars,n) - close(bars,m)) / (ruler * Math.sqrt(n - m)),n-m);
        }
        return new Displacement(0, null);
    }
    private static boolean atLeast(Double value, double threshold) { return value != null && value >= threshold; }

    public static double activity(List<BarCheck> bars, int f, int n, double ruler) {
        int window = Math.min(12, n - f + 1);
        List<Ohlc> valid = bars.subList(n - window, n).stream().filter(b -> b.status() == BarStatus.VALID)
                .map(b -> new Ohlc(b.end(), b.firstDelivery().open(), b.firstDelivery().high(),
                        b.firstDelivery().low(), b.firstDelivery().close())).toList();
        return MarketStructure.range(valid).points() / (1.5958 * ruler * Math.sqrt(window));
    }

    private static boolean newExtreme(List<BarCheck> bars, int f, int slot, int sign, boolean closes) {
        if (slot <= f || !valid(bars, slot)) return false;
        Extreme previous = extreme(bars, f, slot - 1, sign, closes);
        double value = closes ? close(bars,slot) : adverse(bars,slot,sign);
        return previous != null && sign * (value - previous.price()) > 0;
    }

    public static AddSummary addSummary(List<BarCheck> bars, AddView view, int f, int n, int sign) {
        List<Integer> priceNew = new ArrayList<>();
        for (int j = Math.max(f,n-1); j <= n; j++)
            if (newExtreme(bars, f, j, sign, true)) priceNew.add(j);
        Sample aligned = n>0 && n<=view.samples().size() ? view.samples().get(n-1) : null;
        List<AddComparison> comparisons = new ArrayList<>();
        if (!view.present()) return new AddSummary(Add.MISSING,priceNew,false,aligned,comparisons);
        if (view.samples().subList(f - 1, Math.max(f - 1,n - 2)).stream().allMatch(s -> s == null))
            return new AddSummary(Add.INSUFFICIENT,priceNew,true,aligned,comparisons);
        for (int j = Math.max(f,n-1); j <= n; j++) {
            Sample current = view.samples().get(j - 1);
            if (current == null) { comparisons.add(new AddComparison(j,null,null,null,"NO_SAMPLE")); continue; }
            BigDecimal extreme = null;
            for (int k = f; k < j; k++) {
                Sample sample = view.samples().get(k - 1);
                if (sample != null && (extreme == null || sign * sample.value().compareTo(extreme) > 0))
                    extreme = sample.value();
            }
            Boolean newExtreme = extreme==null ? null : sign * current.value().compareTo(extreme)>0;
            comparisons.add(new AddComparison(j,current,extreme,newExtreme,extreme==null ? "NO_BASELINE" : "COMPARED"));
            if (Boolean.TRUE.equals(newExtreme))
                return new AddSummary(Add.CONFIRMATION,priceNew,true,aligned,comparisons);
        }
        if (priceNew.isEmpty()) return new AddSummary(Add.NEUTRAL,priceNew,true,aligned,comparisons);
        return new AddSummary(priceNew.stream().allMatch(j -> view.samples().get(j-1) != null)
                ? Add.DIVERGENCE : Add.UNMATCHED,priceNew,true,aligned,comparisons);
    }

    public static VixSummary volatility(CalendarDay day, List<Vix> points, List<BarCheck> bars, int n,
                                        int sign, double ruler, Displacement z6) {
        return volatility(day,points,bars,n,sign,ruler,z6,true);
    }

    /** @param keepWindows whether the summary records the windows it looked at; they only serve observation */
    static VixSummary volatility(CalendarDay day, List<Vix> points, List<BarCheck> bars, int n,
                                 int sign, double ruler, Displacement z6, boolean keepWindows) {
        Instant t = end(day,n), c = cutoff(day,n);
        List<VixConflict> conflicts = new ArrayList<>();
        List<VixWindow> windows = keepWindows ? new ArrayList<>() : null;
        Vix current = vixWindow(points,"CURRENT",t.minusSeconds(600),c,c,false,conflicts,windows);
        Vix reference = null;
        Instant referenceTime = null;
        for (int minutes : new int[]{30,35,25}) {
            Instant r = t.minusSeconds(minutes * 60L);
            Instant rc = r.plusSeconds(60);
            reference = vixWindow(points,"REFERENCE_"+minutes,r.minusSeconds(600),rc,rc,false,conflicts,windows);
            if (reference != null) {
                referenceTime = r;
                break;
            }
        }
        Double ds = z6.z() == null ? null : close(bars,n) - close(bars,z6.referenceSlot());
        Double dv = current == null || reference == null ? null : Math.log(current.value() / reference.value());
        Volatility state = dv == null || ds == null ? Volatility.U
                : dv >= 0.05 && ds >= sign * 0.25 * ruler * Math.sqrt(6) ? Volatility.Y : Volatility.N;
        return new VixSummary(state,current,reference,referenceTime,dv,ds,conflicts,
                keepWindows ? windows : List.of());
    }

    /** Selects the window's VIX; also records the window unless {@code windows} is null. */
    static Vix vixWindow(List<Vix> points,String name,Instant start,Instant end,Instant cutoff,boolean first,
                         List<VixConflict> conflicts,List<VixWindow> windows) {
        List<VixConflict> actual = new ArrayList<>();
        Vix selected = SessionInputs.vixAt(points,start,end,cutoff,first,label -> actual.add(new VixConflict(name,label,cutoff)));
        conflicts.addAll(actual);
        if (windows != null) windows.add(new VixWindow(name,start,end,cutoff,selected,points.stream().filter(p -> !p.available().isAfter(cutoff)
                && !p.observed().isBefore(start) && !p.observed().isAfter(end)).toList(),actual));
        return selected;
    }

    private static boolean reclaim(List<BarCheck> bars,List<Vwap.Value> vwaps,int f,int n,int sign,
                                   List<ReclaimComparison> trace) {
        var current = vwaps.get(n-1);
        Double now = current.value();
        if (now == null) { trace.add(new ReclaimComparison(n,null,current,"VWAP_UNAVAILABLE")); return false; }
        double close = close(bars,n);
        if (sign*(close-now)>=0) { trace.add(new ReclaimComparison(n,close,current,"NOT_FAVORABLE")); return false; }
        trace.add(new ReclaimComparison(n,close,current,"FAVORABLE"));
        for (int i=Math.max(f,n-2);i<n;i++) {
            var old = vwaps.get(i-1);
            if (old.value()==null) { trace.add(new ReclaimComparison(i,null,old,"VWAP_UNAVAILABLE")); continue; }
            if (!valid(bars,i)) { trace.add(new ReclaimComparison(i,null,old,"PRICE_UNOBSERVED")); continue; }
            double earlier = close(bars,i);
            boolean adverse = sign*(earlier-old.value())>0;
            trace.add(new ReclaimComparison(i,earlier,old,adverse ? "ADVERSE" : "NOT_ADVERSE"));
            if (adverse) return true;
        }
        return false;
    }

    public SideView advance(SpreadDirection side, CalendarDay day, List<BarCheck> bars, List<Vix> vix,
                            AddView add, List<Vwap.Value> vwaps, int f, int n, double ruler, boolean holding) {
        Attempt attempt = attempts.get(side);
        Attempt before = attempt;
        List<String> events = new ArrayList<>();
        if (!valid(bars,n)) {
            previousEvaluable.put(side,false);
            return new SideView(side,false,null,new VixSummary(Volatility.U,null,null,null,null,null),
                    null,State.CONFLICTED_DATA,classifyDetailed(variant,false,null,Volatility.U,null,holding),
                    attempt,null,null,null,false,false,List.of("FROZEN","PRICE_UNOBSERVED"),
                    new SideDiagnostics(before,null,null,null,null,null,null,List.of(),"PRICE_UNOBSERVED"));
        }
        int sign = sign(side);
        var z3 = displacement(bars,f,n,3,sign,ruler);
        var z6 = displacement(bars,f,n,6,sign,ruler);
        var z12 = displacement(bars,f,n,12,sign,ruler);
        boolean burstZ3 = atLeast(z3.z(),1.0);
        Boolean burstPrevious = burstZ3 ? null : newExtreme(bars,f,n-1,sign,false);
        Boolean burstCurrent = burstZ3 || Boolean.TRUE.equals(burstPrevious) ? null : newExtreme(bars,f,n,sign,false);
        boolean burst = burstZ3 || Boolean.TRUE.equals(burstPrevious) || Boolean.TRUE.equals(burstCurrent);
        boolean persistentZ6 = atLeast(z6.z(),1.5);
        Boolean persistentZ12 = persistentZ6 ? null : atLeast(z12.z(),1.5);
        boolean persistent = persistentZ6 || Boolean.TRUE.equals(persistentZ12);
        Double reversalDistance = null;
        List<ReclaimComparison> reclaimTrace = new ArrayList<>();
        VixSummary v = volatility(day,vix,bars,n,sign,ruler,z6,keepWindows);
        AddSummary a = variant.participation() ? addSummary(bars, add, f,n,sign) : null;
        if (attempt != null && n - attempt.lastActive() >= 12) {
            events.add("EXPIRE");
            attempt = null;
        }
        boolean opened = false;
        if (burst) {
            if (attempt != null && attempt.active() && Boolean.TRUE.equals(previousEvaluable.get(side))) {
                attempt = new Attempt(attempt.id(),attempt.openSlot(),attempt.start(),n,attempt.extreme(),
                        attempt.extremeSlot(),attempt.flags(),true);
                events.add("CONTINUE");
            } else {
                int start = Math.max(n - 2,f);
                Extreme x = extreme(bars,start,n,sign,false);
                events.add(attempt == null ? "OPEN" : "REPLACE");
                attempt = new Attempt(++nextId,n,start,n,x.price(),x.slot(),List.of(),true);
                opened = true;
            }
        }
        if (attempt != null) {
            double x = attempt.extreme();
            int xSlot = attempt.extremeSlot();
            List<EvidenceFlag> flags = new ArrayList<>(attempt.flags());
            if (!opened) {
                Extreme candidate = extreme(bars,attempt.start(),n,sign,false);
                if (sign * (candidate.price() - x) > 0) {
                    x = candidate.price();
                    xSlot = candidate.slot();
                    flags.clear();
                    events.add("EXTEND");
                    events.add("FLAGS_CLEARED");
                }
            }
            reversalDistance = sign * (x - close(bars,n));
            if (reversalDistance >= ruler * Math.sqrt(3))
                flag(flags,events,Flag.REVERSAL,n,n > xSlot);
            if (variant.participation()) {
                if (a.outcome() == Add.DIVERGENCE)
                    for (int j : a.priceNew()) flag(flags,events,Flag.ADD_DIV,j,j >= xSlot && j >= attempt.start());
                if (reclaim(bars,vwaps,f,n,sign,reclaimTrace)) flag(flags,events,Flag.VWAP_RECLAIM,n,n > xSlot);
            }
            attempt = new Attempt(attempt.id(),attempt.openSlot(),attempt.start(),attempt.lastActive(),
                    x,xSlot,flags,burst);
            attempts.put(side,attempt);
        } else attempts.remove(side);
        previousEvaluable.put(side,true);
        Price price = persistent ? Price.P : burst ? Price.B : attempt == null ? Price.NONE
                : attempt.flags().isEmpty() ? Price.A_UNRESOLVED : Price.A_CONTRADICTED;
        Classification classification = classifyDetailed(variant,true,price,v.state(),a == null ? null : a.outcome(),holding);
        return new SideView(side,true,price,v,a,classification.state(),classification,attempt,z3,z6,z12,burst,persistent,events,
                new SideDiagnostics(before,burstZ3,burstPrevious,burstCurrent,persistentZ6,persistentZ12,
                        reversalDistance,reclaimTrace,"EVALUATED"));
    }

    private static void flag(List<EvidenceFlag> flags, List<String> events, Flag type, int slot, boolean eligible) {
        if (!eligible) events.add("EVIDENCE_INELIGIBLE(" + type + "," + slot + ")");
        else {
            EvidenceFlag flag = new EvidenceFlag(type,slot);
            if (!flags.contains(flag)) {
                flags.add(flag);
                events.add("CONTRADICT(" + type + "," + slot + ")");
            }
        }
    }

    public static State classify(Variant variant, boolean evaluable, Price price, Volatility v, Add a, boolean holding) {
        return classifyDetailed(variant,evaluable,price,v,a,holding).state();
    }

    public static Classification classifyDetailed(Variant variant, boolean evaluable, Price price, Volatility v, Add a, boolean holding) {
        boolean ep = variant.participation();
        if (!evaluable) return new Classification(0,State.CONFLICTED_DATA,List.of("PRICE_UNOBSERVED"));
        if (price == Price.P || v == Volatility.Y || (price == Price.B && (!ep || a == Add.CONFIRMATION)))
            return new Classification(1,State.BUILDING_OBSERVED,List.of());
        if (ep && holding && price == Price.B && a.missing()) return new Classification(2,State.BUILDING_CONSERVATIVE,List.of());
        if (v == Volatility.U || (ep && a.missing())) {
            List<String> reasons = new ArrayList<>();
            if (v == Volatility.U) reasons.add("VIX_UNDETERMINED");
            if (ep && a.missing()) reasons.add("ADD_" + a.name());
            return new Classification(3,State.CONFLICTED_DATA,reasons);
        }
        if (ep && price == Price.B) return new Classification(4,State.CONFLICTED_ATTEMPT,List.of());
        if (ep && a == Add.CONFIRMATION) return new Classification(5,State.CONFLICTED_LEADING,List.of());
        if (price == Price.A_UNRESOLVED) return new Classification(6,State.CONFLICTED_UNRESOLVED,List.of());
        if (price == Price.A_CONTRADICTED) return new Classification(7,State.DEFICIT,List.of());
        return new Classification(8,State.QUIET,List.of());
    }
}
