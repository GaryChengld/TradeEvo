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
    public record StepEvaluation(int step, String status, String reason) {}
    public record LineAssessment(LineType type, Double price, String availability, Boolean qualifies,
                                 Boolean selected) {}
    public record CandidateAssessment(Pair pair, Mark mark, String disposition) {}
    public record EntryReference(Pair pair, double spot, double vix, double cushion, Line line,
                                 double buffer, State state, String valuationIdentity) {}
    public record ContractTrace(EntryEvaluation.ListingTrace listing,List<StrikeAssessment> strikes,
                                List<MarkAssessment> marks,Double sigmaRemaining,Double cushionMinusDeep,
                                Double cushionMinusPressure) {
        public ContractTrace { strikes = List.copyOf(strikes); marks = List.copyOf(marks); }
    }
    public record SideEntry(SpreadDirection side, int step, String reason, List<Candidate> candidates,
                            Pair selected, Double cushion, EntryReference entry, List<LineAssessment> lines,
                            ContractTrace contractTrace) {
        public SideEntry {
            candidates = List.copyOf(candidates);
            lines = List.copyOf(lines);
        }
        public SideEntry(SpreadDirection side,int step,String reason,List<Candidate> candidates,
                         Pair selected,Double cushion,EntryReference entry,List<LineAssessment> lines) {
            this(side,step,reason,candidates,selected,cushion,entry,lines,null);
        }
        public SideEntry(SpreadDirection side,int step,String reason,List<Candidate> candidates,
                         Pair selected,Double cushion,EntryReference entry) {
            this(side,step,reason,candidates,selected,cushion,entry,List.of(),null);
        }
        @com.fasterxml.jackson.annotation.JsonProperty("steps")
        public List<StepEvaluation> steps() {
            List<StepEvaluation> result = new ArrayList<>();
            for (int i = 5; i <= 8; i++) {
                String status = i < step || i == step && entry != null ? "PASS"
                        : i == step ? "FAIL" : "NOT_EVALUABLE";
                result.add(new StepEvaluation(i,status,i == step ? reason : null));
            }
            return List.copyOf(result);
        }
        @com.fasterxml.jackson.annotation.JsonProperty("candidateAssessments")
        public List<CandidateAssessment> candidateAssessments() {
            return candidates.stream().map(candidate -> {
                String disposition;
                if (candidate.mark() == null) disposition = "VALUATION_UNAVAILABLE";
                else if ("WAIT_NO_VALUATION".equals(reason)) disposition = "SELECTION_NOT_EVALUATED";
                else if (candidate.mark().points().compareTo(Valuations.MIN_CREDIT) < 0) disposition = "BELOW_FLOOR";
                else if (!candidate.pair().equals(selected)) disposition = "OTHER_FLOOR_ELIGIBLE_CANDIDATE";
                else disposition = entry == null ? reason : "SELECTED_FOR_SIDE";
                return new CandidateAssessment(candidate.pair(),candidate.mark(),disposition);
            }).toList();
        }
    }
    public record Entry(String reason, List<SideEntry> sides, EntryReference selected, String valuationIdentity,
                        List<StepEvaluation> globalSteps, List<StepEvaluation> authorizationSteps,
                        String sideSelectionRule) {
        public Entry {
            sides = List.copyOf(sides);
            globalSteps = List.copyOf(globalSteps);
            authorizationSteps = List.copyOf(authorizationSteps);
        }
        @com.fasterxml.jackson.annotation.JsonProperty("sideSteps")
        public Map<SpreadDirection,List<StepEvaluation>> sideSteps() {
            Map<SpreadDirection,List<StepEvaluation>> result = new java.util.EnumMap<>(SpreadDirection.class);
            for (SpreadDirection side : SpreadDirection.values()) {
                result.put(side,sides.stream().filter(s -> s.side() == side).findFirst().map(SideEntry::steps)
                        .orElseGet(() -> java.util.stream.IntStream.rangeClosed(5,8)
                                .mapToObj(i -> new StepEvaluation(i,"NOT_EVALUABLE","GLOBAL_GATE")).toList()));
            }
            return Map.copyOf(result);
        }
    }
    public enum ExitReason { EXIT_SURVIVAL_CAP, EXIT_DATA_GAP, EXIT_DEEP_BREAK, EXIT_DETERIORATION,
        EXIT_HARVEST, EXIT_TIME, EXIT_LATE_DATA }
    public record ExitInputs(boolean lateHold,Double spot,Double sigmaRemaining,BigDecimal survivalCap,
                             MarkAssessment valuation,SideView side,Double activity,Boolean beyondStoredLine,
                             Boolean deteriorationGate,Boolean dataGap,List<Volatility> lateWarnings,
                             List<String> nonApplicableRules) {
        public ExitInputs { lateWarnings = List.copyOf(lateWarnings); nonApplicableRules=List.copyOf(nonApplicableRules); }
    }
    public record ExitCheck(ExitReason reason, List<ExitReason> fired, String deterioration, boolean hold,
                            boolean dataConservative, boolean markUnavailable, Double cushion, Double lateCushion,
                            BigDecimal debit, String valuationIdentity, BigDecimal harvestNumerator, int harvestDenominator,
                            BigDecimal baseHarvestNumerator, List<RuleEvaluation> evaluated, LateConditions lateConditions,ExitInputs inputs) {
        public ExitCheck { fired = List.copyOf(fired); evaluated = List.copyOf(evaluated); }
        public ExitCheck(ExitReason reason,List<ExitReason> fired,String deterioration,boolean hold,
                         boolean dataConservative,boolean markUnavailable,Double cushion,Double lateCushion,
                         BigDecimal debit,String valuationIdentity,BigDecimal harvestNumerator,int harvestDenominator,
                         BigDecimal baseHarvestNumerator,List<RuleEvaluation> evaluated,LateConditions lateConditions) {
            this(reason,fired,deterioration,hold,dataConservative,markUnavailable,cushion,lateCushion,debit,valuationIdentity,
                    harvestNumerator,harvestDenominator,baseHarvestNumerator,evaluated,lateConditions,null);
        }
    }
    public record RuleEvaluation(String rule, String status, String detail) {}
    public record LateConditions(boolean priceValid, Boolean vixDeterminate, Boolean stateFavorable,
                                 Double effectiveVix, Boolean cushionPass, Boolean linePass,
                                 Boolean warningsPass) {}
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
            return globalFailure(2,"NO_TRADE_DATA_GAP");
        if (observed.stream().anyMatch(b -> b.status() == BarStatus.PENDING))
            return globalFailure(2,"WAIT_BAR_PENDING");
        if (current == null) return globalFailure(3,"WAIT_VIX_STALE");
        if (activity > 1.50) return globalFailure(4,"WAIT_ACTIVITY");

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
            return new Entry(reason,checks,null,snapshotId,globalPassed(),notAuthorized("NO_SIDE_PASSED"),null);
        }
        SideChoice choice=selectSide(passed);
        EntryReference selected=choice.selected();
        String rule=choice.rule();
        if (selected==null) return new Entry("WAIT_SIDE_TIE",checks,null,snapshotId,globalPassed(),
                List.of(new StepEvaluation(9,"FAIL","WAIT_SIDE_TIE"),new StepEvaluation(10,"NOT_EVALUABLE",null)),rule);
        String reason = selected.pair().side() == SpreadDirection.BULL_PUT ? "ENTER_PCS" : "ENTER_CCS";
        return new Entry(reason,checks,selected,snapshotId,globalPassed(),
                List.of(new StepEvaluation(9,"PASS",rule),new StepEvaluation(10,"PASS",reason)),rule);
    }

    record SideChoice(EntryReference selected,String rule) {}

    /** Shared pure selection for supplied-buffer rule-level verification. */
    static SideChoice selectSide(List<EntryReference> passed) {
        EntryReference selected = passed.getFirst();
        String rule = "ONLY_ELIGIBLE_SIDE";
        if (passed.size() == 2) {
            EntryReference other = passed.getLast();
            if (selected.state() != other.state()) {
                rule = "DEFICIT_PREFERENCE";
                if (other.state() == State.DEFICIT) selected = other;
            } else if (Math.abs(selected.buffer() - other.buffer()) >= 0.25) {
                rule = "RANGE_BUFFER";
                if (other.buffer() > selected.buffer()) selected = other;
            } else return new SideChoice(null,"WAIT_SIDE_TIE");
        }
        return new SideChoice(selected,rule);
    }

    private static List<StepEvaluation> globalPassed() {
        return java.util.stream.IntStream.rangeClosed(1,4).mapToObj(i -> new StepEvaluation(i,"PASS",null)).toList();
    }
    private static List<StepEvaluation> notAuthorized(String reason) {
        return List.of(new StepEvaluation(9,"NOT_EVALUABLE",reason),new StepEvaluation(10,"NOT_EVALUABLE",reason));
    }
    private static Entry globalFailure(int gate,String reason) {
        var steps = java.util.stream.IntStream.rangeClosed(1,4).mapToObj(i -> new StepEvaluation(i,
                i < gate ? "PASS" : i == gate ? "FAIL" : "NOT_EVALUABLE", i == gate ? reason : null)).toList();
        return new Entry(reason,List.of(),null,null,steps,notAuthorized("GLOBAL_GATE"),null);
    }

    private static SideEntry contract(Variant variant, LocalDate date, SpreadDirection side, SideView view,
                                      double spot, double vix, double sigma, int f, int n, Instant cutoff,
                                      List<BarCheck> bars, List<Listing> listings, Supplier<Snapshot> valuation,
                                      List<Vwap.Value> vwaps, PriorLevels prior) {
        List<EntryEvaluation.ListingTrace> listingTrace = new ArrayList<>();
        List<StrikeAssessment> strikeTrace = new ArrayList<>();
        List<MarkAssessment> markTrace = new ArrayList<>();
        Listing listing = EntryEvaluation.listingAt(listings,side,date,cutoff,listingTrace::add);
        if (listing == null) return failure(side,"WAIT_NO_VALUATION",List.of(),null,null,
                new ContractTrace(listingTrace.getFirst(),strikeTrace,markTrace,sigma,null,null));
        List<Pair> pairs = Valuations.candidatePairs(listing,side,spot,sigma,strikeTrace::add);
        if (pairs.isEmpty()) return failure(side,"NO_CONTRACT(EMPTY)",List.of(),null,null,
                new ContractTrace(listingTrace.getFirst(),strikeTrace,markTrace,sigma,null,null));
        Snapshot snapshot = valuation.get();
        List<Candidate> candidates = pairs.stream().map(p -> new Candidate(p,
                snapshot == null ? null : snapshot.mark(p,markTrace::add), null)).toList();
        ContractTrace initialTrace = new ContractTrace(listingTrace.getFirst(),strikeTrace,markTrace,sigma,null,null);
        if (candidates.stream().anyMatch(c -> c.mark() == null))
            return failure(side,"WAIT_NO_VALUATION",candidates,null,null,initialTrace);
        Candidate selected = candidates.stream().filter(c -> c.mark().points().compareTo(Valuations.MIN_CREDIT) >= 0)
                .max(Comparator.comparingDouble(c -> side.distance(spot,c.pair().shortStrike().doubleValue()))).orElse(null);
        if (selected == null) return failure(side,"NO_CONTRACT(FLOOR)",candidates,null,null,initialTrace);
        Pair pair = selected.pair();
        if (selected.mark().points().compareTo(CREDIT_CAP) > 0)
            return failure(side,"NO_CONTRACT(CAP)",candidates,pair,null,initialTrace);
        double strike = pair.shortStrike().doubleValue();
        double c0 = side.distance(spot,strike) / sigma;
        ContractTrace placementTrace = new ContractTrace(listingTrace.getFirst(),strikeTrace,markTrace,sigma,c0-0.40,c0-0.70);
        if (placementRejected(c0)) return failure(side,"NO_CONTRACT(PLACEMENT)",candidates,pair,c0,placementTrace);
        int sign = sign(side);
        Extreme range = extreme(bars,f,n,sign,false);
        List<Line> possible = new ArrayList<>();
        List<LineAssessment> assessed = new ArrayList<>();
        if (variant.participation()) addLine(possible,vwaps.get(n-1).value(),LineType.VWAP);
        else assessed.add(new LineAssessment(LineType.VWAP,null,"VARIANT_NOT_APPLICABLE",null,false));
        if (variant.participation() && vwaps.get(n-1).value() == null)
            assessed.add(new LineAssessment(LineType.VWAP,null,vwaps.get(n-1).status().name(),null,false));
        if (range.slot() <= n - 3) addLine(possible,range.price(),LineType.SESSION_EXTREME);
        else assessed.add(new LineAssessment(LineType.SESSION_EXTREME,range.price(),"EXTREME_TOO_RECENT",null,false));
        if (view.state() == State.DEFICIT) addLine(possible,view.attempt().extreme(),LineType.ATTEMPT);
        else assessed.add(new LineAssessment(LineType.ATTEMPT,null,"STATE_NOT_DEFICIT",null,false));
        addLine(possible,prior.high(),LineType.PREV_HIGH);
        addLine(possible,prior.low(),LineType.PREV_LOW);
        addLine(possible,prior.close(),LineType.PREV_CLOSE);
        if (prior.high() == null) assessed.add(new LineAssessment(LineType.PREV_HIGH,null,prior.rangeReason(),null,false));
        if (prior.low() == null) assessed.add(new LineAssessment(LineType.PREV_LOW,null,prior.rangeReason(),null,false));
        if (prior.close() == null) assessed.add(new LineAssessment(LineType.PREV_CLOSE,null,prior.closeReason(),null,false));
        Line line = possible.stream().filter(l -> qualifiesLine(l,sign,spot,strike,sigma))
                .min(Comparator.comparingDouble(l -> Math.abs(l.price() - spot))).orElse(null);
        for (Line candidate : possible) assessed.add(new LineAssessment(candidate.type(),candidate.price(),"AVAILABLE",
                qualifiesLine(candidate,sign,spot,strike,sigma),candidate.equals(line)));
        double buffer = sign * (strike - range.price()) / sigma;
        return new SideEntry(side,8,"PASS",candidates,pair,c0,
                new EntryReference(pair,spot,vix,c0,line,buffer,view.state(),snapshot.identity()),assessed,placementTrace);
    }
    static boolean placementRejected(double cushion) { return cushion<=0.40; }
    private static boolean qualifiesLine(Line line,int sign,double spot,double strike,double sigma) {
        return sign * (line.price() - spot) > 0 && sign * (strike - line.price()) > 0
                && sign * (strike - line.price()) / sigma > 0.70;
    }
    private static void addLine(List<Line> lines, Double value, LineType type) {
        if (value != null) lines.add(new Line(value,type));
    }
    private static SideEntry failure(SpreadDirection side,String reason,List<Candidate> candidates,Pair pair,Double c,
                                     ContractTrace trace) {
        return new SideEntry(side,7,reason,candidates,pair,c,null,List.of(),trace);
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
        return exit(slot,entry,credit,bars,view,activity,lateWarnings,snapshot,lateHold,null);
    }

    /** arm is null for the frozen stack. A suppressed condition is still computed and recorded. */
    static ExitCheck exit(int slot, EntryReference entry, BigDecimal credit, List<BarCheck> bars,
                          SideView view, Double activity, List<Volatility> lateWarnings,
                          Snapshot snapshot, boolean lateHold, ExitArm arm) {
        boolean comparator = arm == ExitArm.A3_HOLD;
        List<ExitReason> met = new ArrayList<>();
        List<MarkAssessment> markTrace = new ArrayList<>();
        Mark mark = snapshot == null ? null : snapshot.mark(entry.pair(),markTrace::add);
        BigDecimal debit = mark == null ? null : mark.points();
        List<ExitReason> fired = new ArrayList<>();
        BigDecimal cap = credit == null ? null : credit.multiply(FOUR);
        if (debit != null && debit.compareTo(cap) >= 0)
            fired.add(ExitReason.EXIT_SURVIVAL_CAP);
        boolean evaluable = valid(bars,slot);
        Double spot = evaluable ? close(bars,slot) : null;
        Double sigma = evaluable ? remainingSigma(entry.spot(),entry.vix(),slot) : null;
        Double c = evaluable ? entry.pair().side().distance(spot,entry.pair().shortStrike().doubleValue()) / sigma : null;
        Boolean gap = null, beyondEvidence = null, deteriorationGate = null;
        boolean conservative = false;
        String deterioration = null;
        boolean hold = false;
        Double lateCushion = null;
        LateConditions lateConditions = null;
        BigDecimal numerator = null;
        BigDecimal baseNumerator = null;
        int denominator = 1;
        if (lateHold) {
            if (!evaluable) fired.add(ExitReason.EXIT_LATE_DATA);
            else if (c <= 0.40) fired.add(ExitReason.EXIT_DEEP_BREAK);
            suppress(arm,true,fired,met);
        } else {
            gap = dataGap(bars);
            if (gap) fired.add(ExitReason.EXIT_DATA_GAP);
            if (evaluable) {
                if (c <= 0.40) fired.add(ExitReason.EXIT_DEEP_BREAK);
                boolean beyond = entry.line() != null
                        && sign(entry.pair().side()) * (spot - entry.line().price()) > 0;
                beyondEvidence = beyond;
                deteriorationGate = view.state().building() || activity > 1.50;
                if (deteriorationGate) {
                    if (c <= 0.70) deterioration = "CUSHION";
                    else if (beyond) deterioration = "STRUCTURE";
                    if (deterioration != null) fired.add(ExitReason.EXIT_DETERIORATION);
                }
                baseNumerator = credit.multiply(RHO).multiply(BigDecimal.valueOf(Math.min(120, (78-slot)*5)));
                numerator = view.state().favorable() ? baseNumerator : credit.multiply(RHO);
                denominator = view.state().favorable() ? 120 : 1;
                if (harvestEligible(debit,HARVEST_FEE,numerator,denominator))
                    fired.add(ExitReason.EXIT_HARVEST);
            }
            suppress(arm,false,fired,met);
            if (evaluable) {
                if (slot == 75 && fired.isEmpty()) {
                    boolean beyond = Boolean.TRUE.equals(beyondEvidence);
                    Vix current = view.volatility().current();
                    Double effectiveVix = current == null ? null : Math.max(entry.vix(),current.value());
                    if (effectiveVix != null) lateCushion = c * entry.vix() / effectiveVix;
                    hold = current != null && view.volatility().state() != Volatility.U && view.state().favorable()
                            && lateCushion >= 2 && !beyond && lateWarnings.stream().noneMatch(w -> w == Volatility.Y);
                    lateConditions = new LateConditions(true,current != null && view.volatility().state() != Volatility.U,
                            view.state().favorable(),effectiveVix,lateCushion == null ? null : lateCushion >= 2,
                            !beyond,lateWarnings.stream().noneMatch(w -> w == Volatility.Y));
                }
            }
            if (slot == 75 && fired.isEmpty() && !hold) {
                if (lateConditions == null) lateConditions = new LateConditions(false,null,null,null,null,null,null);
                if (!comparator) fired.add(ExitReason.EXIT_TIME);
            }
        }
        boolean lateEligible = hold;
        if (comparator && !lateHold && slot == 75) hold = true;
        ExitReason reason = fired.isEmpty() ? null : fired.getFirst();
        if (reason != null) {
            conservative = reason == ExitReason.EXIT_DATA_GAP || reason == ExitReason.EXIT_LATE_DATA
                    || (reason == ExitReason.EXIT_DETERIORATION && view.state() == State.BUILDING_CONSERVATIVE && activity <= 1.50)
                    || (reason == ExitReason.EXIT_HARVEST && debit.multiply(BigDecimal.valueOf(120)).compareTo(
                    credit.multiply(RHO).multiply(BigDecimal.valueOf(Math.min(120,(78-slot)*5)))) > 0
                    && (view.state() == State.CONFLICTED_DATA || view.state() == State.BUILDING_CONSERVATIVE));
        }
        List<RuleEvaluation> evaluated = new ArrayList<>();
        // Statuses describe every condition met; suppressed ones are relabelled below.
        List<ExitReason> acted = fired;
        if (arm != null) {
            fired = new ArrayList<>(met);
            if (acted.contains(ExitReason.EXIT_TIME)) fired.add(ExitReason.EXIT_TIME);
        }
        evaluated.add(rule("R1",debit != null,fired.contains(ExitReason.EXIT_SURVIVAL_CAP),debit == null ? "MARK_UNAVAILABLE" : null));
        if (lateHold) {
            evaluated.add(rule("EXIT_LATE_DATA",true,fired.contains(ExitReason.EXIT_LATE_DATA),null));
            evaluated.add(rule("R2",evaluable,fired.contains(ExitReason.EXIT_DEEP_BREAK),evaluable ? null : "PRICE_UNOBSERVED"));
        } else {
            evaluated.add(rule("D",true,fired.contains(ExitReason.EXIT_DATA_GAP),null));
            evaluated.add(rule("R2",evaluable,fired.contains(ExitReason.EXIT_DEEP_BREAK),evaluable ? null : "PRICE_UNOBSERVED"));
            evaluated.add(rule("R3",evaluable,fired.contains(ExitReason.EXIT_DETERIORATION),
                    !evaluable ? "PRICE_UNOBSERVED" : !Boolean.TRUE.equals(deteriorationGate) ? "DETERIORATION_GATE_FALSE" : deterioration));
            evaluated.add(rule("H",evaluable && debit != null,fired.contains(ExitReason.EXIT_HARVEST),
                    !evaluable ? "PRICE_UNOBSERVED" : debit == null ? "MARK_UNAVAILABLE" : null));
            if (slot == 75) evaluated.add(lateConditions == null ? new RuleEvaluation("L","NOT_EVALUATED","EARLIER_EXIT")
                    : new RuleEvaluation("L",hold ? "HOLD" : "FIRED",null));
        }
        if (arm != null) evaluated.replaceAll(e -> relabel(arm,lateHold,lateEligible,e));
        fired = acted;
        return new ExitCheck(reason,fired,deterioration,hold && reason == null,conservative,debit == null,c,
                lateCushion,debit,snapshot == null ? null : snapshot.identity(),numerator,denominator,baseNumerator,evaluated,lateConditions,
                new ExitInputs(lateHold,spot,sigma,cap,markTrace.isEmpty()?null:markTrace.getFirst(),view,activity,
                        beyondEvidence,deteriorationGate,gap,lateWarnings,
                        lateHold ? List.of("D","R3","H","L") : slot==75 ? List.of("EXIT_LATE_DATA") : List.of("EXIT_LATE_DATA","L")));
    }

    private static void suppress(ExitArm arm, boolean lateHold, List<ExitReason> fired, List<ExitReason> met) {
        if (arm == null) return;
        met.addAll(fired);
        fired.removeIf(reason -> arm.suppresses(reason,lateHold));
    }

    private static RuleEvaluation relabel(ExitArm arm, boolean lateHold, boolean lateEligible, RuleEvaluation e) {
        if (e.rule().equals("L")) return arm == ExitArm.A3_HOLD
                ? new RuleEvaluation("L",lateEligible ? "SUPPRESSED_CONDITION_FALSE" : "SUPPRESSED_CONDITION_TRUE",null) : e;
        ExitReason reason = switch (e.rule()) {
            case "R1" -> ExitReason.EXIT_SURVIVAL_CAP;
            case "D" -> ExitReason.EXIT_DATA_GAP;
            case "R2" -> ExitReason.EXIT_DEEP_BREAK;
            case "R3" -> ExitReason.EXIT_DETERIORATION;
            case "H" -> ExitReason.EXIT_HARVEST;
            default -> ExitReason.EXIT_LATE_DATA;
        };
        if (!arm.suppresses(reason,lateHold) || e.status().equals("NOT_EVALUABLE")) return e;
        return new RuleEvaluation(e.rule(),e.status().equals("FIRED") ? "SUPPRESSED_CONDITION_TRUE"
                : "SUPPRESSED_CONDITION_FALSE",e.detail());
    }

    /** Pure formula for rule-level verification of the specification's hypothetical fee cases.
     * The production decision always supplies the frozen HARVEST_FEE. */
    static boolean harvestEligible(BigDecimal debit,BigDecimal fee,BigDecimal numerator,int denominator) {
        return debit != null && debit.compareTo(fee) >= 0
                && debit.multiply(BigDecimal.valueOf(denominator)).compareTo(numerator) <= 0;
    }

    private static RuleEvaluation rule(String rule,boolean evaluated,boolean fired,String detail) {
        return new RuleEvaluation(rule,evaluated ? fired ? "FIRED" : "NO_TRIGGER" : "NOT_EVALUABLE",detail);
    }
}
