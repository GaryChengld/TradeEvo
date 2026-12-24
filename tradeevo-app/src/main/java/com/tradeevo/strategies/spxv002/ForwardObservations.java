package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv002.V002Inputs.*;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;

/** As-of native observations, including immutable slot samples and diagnostic provenance. */
public final class ForwardObservations {
    public enum SpyState { SPY_PENDING, SPY_VALID, SPY_CONFLICT }
    public enum Pending { NO_RECORD, ONLY_INELIGIBLE, ONLY_INVALID }
    public record SpySlot(SpyState state, Pending pending, BigDecimal volume, Instant decisiveAt) {}
    public record AddCandidate(Identity identity,int revision,Instant observation,Instant firstAvailable,BigDecimal value,
                               String disposition) {}
    public record AddSlotAssessment(int slot,Instant sourceCutoff,Sample selected,List<AddCandidate> candidates,List<Notice> notices) {
        public AddSlotAssessment { candidates=List.copyOf(candidates); notices=List.copyOf(notices); }
    }
    public record ReadingAudit(Reading reading, String eligibility, boolean repeatedRevision,
                               boolean afterNominalEnd, List<Long> priorNativeReceipts,
                               List<Long> sameRevisionDifferentValue, List<Long> declaredSupersedesReceipts,
                               Integer alignedSpySlot, String spyVolumeEvidence,Integer alignedAddSlot,Boolean afterAddSlotCutoff) {
        public ReadingAudit {
            priorNativeReceipts = List.copyOf(priorNativeReceipts);
            sameRevisionDifferentValue = List.copyOf(sameRevisionDifferentValue);
            declaredSupersedesReceipts = List.copyOf(declaredSupersedesReceipts);
        }
    }
    public record SpyInputAssessment(Reading reading,Integer alignedSlot,String disposition) {}
    public record SpyEvaluation(Instant cutoff,List<SpySlot> slots,List<SpyInputAssessment> assessments) {
        public SpyEvaluation { slots = List.copyOf(slots); assessments = List.copyOf(assessments); }
    }
    public record SessionReadingAudit(Instant assessedThrough,List<ReadingAudit> add,List<ReadingAudit> spy,
                                      List<Notice> addResolutionNotices,List<ClockNotice> clockNotices,
                                      SpyEvaluation finalSpyAssessment,List<AddSlotAssessment> fixedAddAssessments) {
        public SessionReadingAudit {
            add = List.copyOf(add); spy = List.copyOf(spy);
            addResolutionNotices = List.copyOf(addResolutionNotices); clockNotices = List.copyOf(clockNotices);
            fixedAddAssessments=List.copyOf(fixedAddAssessments);
        }
    }
    public record AddView(boolean present, List<Sample> samples, List<Notice> notices,
                          List<ReadingAudit> readings,List<HistoricalObservations.SampleAssignment> historicalAssignments,
                          List<AddSlotAssessment> forwardAssignments) {
        public AddView {
            samples = java.util.Collections.unmodifiableList(new ArrayList<>(samples));
            notices = List.copyOf(notices);
            readings = List.copyOf(readings);
            historicalAssignments = List.copyOf(historicalAssignments); forwardAssignments=List.copyOf(forwardAssignments);
        }
        public AddView(boolean present,List<Sample> samples,List<Notice> notices,List<ReadingAudit> readings,
                       List<HistoricalObservations.SampleAssignment> historicalAssignments) {
            this(present,samples,notices,readings,historicalAssignments,List.of());
        }
        public AddView(boolean present,List<Sample> samples,List<Notice> notices,List<ReadingAudit> readings) {
            this(present,samples,notices,readings,List.of(),List.of());
        }
        public AddView(boolean present,List<Sample> samples,List<Notice> notices) {
            this(present,samples,notices,List.of(),List.of());
        }
    }
    private record Resolved(Reading first, Instant firstAvailable, int revision, BigDecimal value) {}
    private record AddSet(List<Resolved> readings, List<Notice> notices) {}
    private final CalendarDay day;
    private final Designation designation;
    private final List<Reading> records = new ArrayList<>();
    private final List<ClockNotice> clockNotices = new ArrayList<>();
    private final Map<Integer, Sample> fixed = new HashMap<>();
    private final Map<Integer, List<Notice>> fixedConflicts = new HashMap<>();
    private final Map<Integer,AddSlotAssessment> fixedAssignments = new LinkedHashMap<>();
    private Instant watermark;

    public Instant completedWatermark() { return watermark; }

    public ForwardObservations(CalendarDay day, Designation designation, V002Journal journal) {
        this.day = day;
        this.designation = designation;
        designation.validate(day);
        journal.append(V002Journal.Requirement.R4, designation.recordedAt(), null, null, null,
                designation.evidence(), designation);
    }

    /** Supply all receipts through a watermark before asking for a view. */
    public void receive(List<Reading> arrivals, Instant through) {
        if (watermark != null && through.isBefore(watermark))
            throw new IllegalArgumentException("Watermark moved backward");
        for (Reading r : arrivals) {
            if (r.available() == null || r.available().isAfter(through)
                    || (watermark != null && !r.available().isAfter(watermark)))
                throw new IllegalArgumentException("Receipt not in the new visibility window");
        }
        records.addAll(arrivals);
        watermark = through;
    }

    public void clockNotice(ClockNotice notice) {
        clockNotices.add(notice);
    }

    private void requireVisibleThrough(Instant cutoff) {
        if (watermark == null || watermark.isBefore(cutoff))
            throw new IllegalStateException("Input watermark is incomplete");
    }

    private Notice notice(String code, String detail, Reading r) {
        return new Notice(code, detail, r.identity(), r.recordId(), r.available());
    }

    private boolean eligible(Reading r, Symbol symbol, Instant c, List<Notice> notices) {
        if (r.symbol() != symbol || !day.date().equals(r.session()) || r.available().isAfter(c)) return false;
        if (r.source()==null) {
            notices.add(notice(symbol + "_UNATTESTED",r.unattestedReason(),r));
            return false;
        }
        String source = designation.source(symbol);
        if (source == null || !source.equals(r.source())) {
            notices.add(notice("SOURCE_NOT_DESIGNATED", null, r));
            return false;
        }
        String failure = r.unattestedReason();
        if (failure != null || r.evidence() == Evidence.MODELED) {
            notices.add(notice(symbol + "_UNATTESTED", failure == null ? "MODELED" : failure, r));
            return false;
        }
        return true;
    }

    private static final Comparator<Resolved> ADD_ORDER = Comparator
            .comparing((Resolved r) -> r.first.observation()).thenComparing(Resolved::firstAvailable).reversed()
            .thenComparing(r -> r.first.key());

    private AddSet addSet(Instant cutoff) {
        List<Notice> notices = new ArrayList<>();
        Map<Identity, List<Reading>> groups = new LinkedHashMap<>();
        for (Reading r : records) {
            if (eligible(r, Symbol.ADD, cutoff, notices))
                groups.computeIfAbsent(r.identity(), key -> new ArrayList<>()).add(r);
        }
        List<Resolved> readings = new ArrayList<>();
        for (List<Reading> group : groups.values()) {
            Reading first = group.stream().min(Comparator.comparing(Reading::available)).orElseThrow();
            if (group.stream().anyMatch(r -> !Objects.equals(r.sourceTime(), first.sourceTime())
                    || r.semantics() != first.semantics()
                    || (r.semantics() == Semantics.INTERVAL && !Objects.equals(r.interval(), first.interval())))) {
                group.forEach(r -> notices.add(notice("ADD_IDENTITY_CONFLICT", null, r)));
                continue;
            }
            int revision = group.stream().mapToInt(Reading::revision).max().orElseThrow();
            for (Reading r : group) {
                if (r.supersedes() != null && group.stream().noneMatch(previous ->
                        r.supersedes().equals(previous.recordId()) && previous.revision() < r.revision()))
                    notices.add(notice("REVISION_CHAIN_ANOMALY", null, r));
            }
            List<Reading> highest = group.stream().filter(r -> r.revision() == revision).toList();
            BigDecimal value = highest.getFirst().value();
            if (highest.stream().anyMatch(r -> !equalValue(r.value(), highest.getFirst().value()))) {
                highest.forEach(r -> notices.add(notice("ADD_OBS_CONFLICT", null, r)));
                value = null;
            }
            readings.add(new Resolved(first, first.available(), revision, value));
        }
        readings.sort(ADD_ORDER);
        return new AddSet(readings, notices);
    }

    private static boolean equalValue(BigDecimal a, BigDecimal b) {
        return a == null ? b == null : b != null && a.compareTo(b) == 0;
    }

    private boolean aligned(Resolved r, int slot) {
        Instant start = end(day, slot - 1), finish = end(day, slot);
        Instant observation = r.first.observation();
        return observation.isAfter(start) && !observation.isAfter(finish)
                && (r.first.semantics() != Semantics.INTERVAL
                || (!r.first.interval().start().isBefore(start) && !r.first.interval().end().isAfter(finish)));
    }

    private Sample choose(int slot) {
        Instant c = cutoff(day, slot);
        AddSet set = addSet(c);
        var eligible = set.readings.stream().filter(r -> r.value != null && aligned(r, slot)).toList();
        int index = 0;
        List<Notice> conflicts = new ArrayList<>();
        fixedConflicts.put(slot,conflicts);
        while (index < eligible.size()) {
            Resolved best = eligible.get(index);
            int finish = index + 1;
            while (finish < eligible.size()
                    && eligible.get(finish).first.observation().equals(best.first.observation())) finish++;
            var tied = eligible.subList(index, finish).stream()
                    .filter(r -> r.firstAvailable.equals(best.firstAvailable)).toList();
            if (tied.stream().allMatch(r -> equalValue(r.value, best.value))) {
                List<Provenance> provenance = tied.stream()
                        .sorted(Comparator.comparing(r -> r.first.key()))
                        .map(r -> new Provenance(r.first.identity(), r.revision)).toList();
                Sample sample = new Sample(best.value,best.first.observation(),best.firstAvailable,provenance,slot,null);
                recordAddAssignment(slot,c,set,conflicts,sample);
                return sample;
            }
            tied.forEach(r -> conflicts.add(notice("ADD_OBS_CONFLICT","SLOT_TIE",r.first)));
            index = finish;
        }
        recordAddAssignment(slot,c,set,conflicts,null);
        return null;
    }

    private void recordAddAssignment(int slot,Instant cutoff,AddSet set,List<Notice> conflicts,Sample selected) {
        List<AddCandidate> candidates = new ArrayList<>();
        for (Resolved item : set.readings()) {
            if (item.first().observation().isAfter(end(day,slot)) || !item.first().observation().isAfter(end(day,slot-1))) continue;
            String disposition = item.value()==null ? "VALUE_CONFLICT" : !aligned(item,slot) ? "NOT_CONTAINED"
                    : conflicts.stream().anyMatch(n -> item.first().identity().equals(n.identity())) ? "SLOT_TIE_CONFLICT"
                    : selected!=null && selected.provenance().contains(new Provenance(item.first().identity(),item.revision()))
                    ? "SELECTED_EQUIVALENCE_MEMBER" : "NOT_SELECTED";
            candidates.add(new AddCandidate(item.first().identity(),item.revision(),item.first().observation(),
                    item.firstAvailable(),item.value(),disposition));
        }
        List<Notice> notices = new ArrayList<>(set.notices());
        notices.addAll(conflicts);
        fixedAssignments.put(slot,new AddSlotAssessment(slot,cutoff,selected,candidates,notices));
    }

    public AddView addAt(int slot, int origin) {
        Instant c = cutoff(day, slot);
        requireVisibleThrough(c);
        AddSet set = addSet(c);
        List<Sample> samples = new ArrayList<>();
        for (int j = 1; j <= slot; j++) {
            if (!fixed.containsKey(j)) fixed.put(j, choose(j));
            samples.add(j < origin ? null : fixed.get(j));
        }
        boolean present = set.readings.stream().anyMatch(r ->
                !r.first.observation().isBefore(end(day, slot).minusSeconds(600))
                        && !r.first.observation().isAfter(c));
        List<Notice> notices = new ArrayList<>(set.notices);
        for (int j = origin; j <= slot; j++) notices.addAll(fixedConflicts.getOrDefault(j,List.of()));
        clockNotices.stream().filter(n -> !n.visibleAt().isAfter(c)).forEach(n -> notices.add(
                new Notice("CLOCK_STATUS_NOTICE",n.detail(),n.identity(),null,n.visibleAt())));
        for (Resolved reading : set.readings) {
            for (int j = origin; j <= slot; j++) {
                Instant start = end(day, j - 1), finish = end(day, j);
                if (!reading.first.observation().isAfter(start) || reading.first.observation().isAfter(finish)) continue;
                if (!aligned(reading,j)) notices.add(notice("ADD_SAMPLE_NOT_CONTAINED", null, reading.first));
                else if (reading.firstAvailable.isAfter(cutoff(day,j)))
                    notices.add(notice("ADD_LATE_OBSERVATION", null, reading.first));
                else {
                    for (Reading r : records) {
                        if (r.identity().equals(reading.first.identity()) && r.revision() != null && r.revision() > 0
                                && r.available().isAfter(cutoff(day,j)) && !r.available().isAfter(c))
                            notices.add(notice("ADD_REVISION_AFTER_SNAPSHOT", null, r));
                    }
                }
            }
        }
        // A member can disappear from the current resolved reading set after an identity conflict.
        // Its fixed-sample provenance still owns subsequent revision notices.
        for (int j = origin; j <= slot; j++) {
            Sample sample = fixed.get(j);
            if (sample == null) continue;
            Instant fixedCutoff = cutoff(day,j);
            for (Provenance member : sample.provenance()) {
                for (Reading r : records) {
                    if (!member.identity().equals(r.identity()) || r.revision() == null || r.revision() == 0
                            || !r.available().isAfter(fixedCutoff) || r.available().isAfter(c)) continue;
                    notices.add(notice("ADD_REVISION_AFTER_SNAPSHOT",null,r));
                }
            }
        }
        List<ReadingAudit> readings = readingAudits(Symbol.ADD,c,end(day,slot));
        return new AddView(present,samples,notices.stream().distinct().toList(),readings,List.of(),
                fixedAssignments.values().stream().filter(a -> a.slot()>=origin && a.slot()<=slot).toList());
    }

    /** Receipt classifications as of the supplied watermark; independent of the final trading check. */
    public SessionReadingAudit sessionReadingAudit(Instant through) {
        requireVisibleThrough(through);
        int observedSlots = 0;
        while (observedSlots<76 && !cutoff(day,observedSlots+1).isAfter(through)) observedSlots++;
        return new SessionReadingAudit(through,readingAudits(Symbol.ADD,through,end(day,78)),
                readingAudits(Symbol.SPY,through,end(day,78)),addSet(through).notices(),
                clockNotices.stream().filter(n -> !n.visibleAt().isAfter(through)).toList(),
                evaluateSpy(observedSlots,through),List.copyOf(fixedAssignments.values()));
    }

    private List<ReadingAudit> readingAudits(Symbol symbol,Instant visibility,Instant nominalEnd) {
        List<ReadingAudit> readings = new ArrayList<>();
        List<Reading> priorRecords = new ArrayList<>();
        for (Reading r : records) {
            if (r.symbol() != symbol || r.available().isAfter(visibility)) continue;
            String eligibility = !day.date().equals(r.session()) ? "OTHER_SESSION"
                    : r.source()==null ? r.unattestedReason()
                    : designation.source(symbol) == null || !designation.source(symbol).equals(r.source())
                    ? "SOURCE_NOT_DESIGNATED" : r.unattestedReason();
            if (eligibility == null) eligibility = r.evidence() == Evidence.MODELED ? "MODELED" : "ATTESTED";
            boolean identified = r.session() != null && r.source() != null && r.symbol() != null && r.key() != null;
            var related = identified ? priorRecords.stream().filter(p -> p.identity().equals(r.identity())).toList()
                    : List.<Reading>of();
            boolean repeated = identified && priorRecords.stream().anyMatch(p -> p.identity().equals(r.identity())
                    && Objects.equals(p.revision(),r.revision()) && equalValue(p.value(),r.value()));
            Integer alignedSlot = null;
            String volumeEvidence = null;
            if (symbol == Symbol.SPY) {
                for (int j=1; j<=78 && r.interval()!=null; j++) {
                    if (end(day,j-1).equals(r.interval().start()) && end(day,j).equals(r.interval().end())) {
                        alignedSlot = j;
                        break;
                    }
                }
                volumeEvidence = !r.valueFieldPresent() ? "FIELD_ABSENT" : r.value() == null ? "NON_NUMERIC"
                        : r.value().signum() == 0 ? "ZERO_VOLUME" : positiveInteger(r.value()) ? "POSITIVE_INTEGER"
                        : "NON_POSITIVE_OR_NON_INTEGER";
            }
            Integer addSlot = null;
            if (symbol==Symbol.ADD && r.observation()!=null) for (int i=1;i<=78;i++)
                if (r.observation().isAfter(end(day,i-1)) && !r.observation().isAfter(end(day,i))) { addSlot=i; break; }
            readings.add(new ReadingAudit(r,eligibility,repeated,
                    r.observation() != null && r.observation().isAfter(nominalEnd),
                    related.stream().map(Reading::sequence).toList(),
                    related.stream().filter(p -> Objects.equals(p.revision(),r.revision())
                            && !equalValue(p.value(),r.value())).map(Reading::sequence).toList(),
                    related.stream().filter(p -> r.supersedes() != null && r.supersedes().equals(p.recordId()))
                            .map(Reading::sequence).toList(),alignedSlot,volumeEvidence,addSlot,
                    addSlot==null ? null : r.available().isAfter(cutoff(day,addSlot))));
            priorRecords.add(r);
        }
        return List.copyOf(readings);
    }

    public List<SpySlot> spyAt(int slot) { return spyEvaluationAt(slot).slots(); }

    public SpyEvaluation spyEvaluationAt(int slot) {
        Instant c = cutoff(day,slot);
        requireVisibleThrough(c);
        return evaluateSpy(slot,c);
    }

    private SpyEvaluation evaluateSpy(int slot,Instant asOf) {
        List<SpySlot> slots = new ArrayList<>();
        List<SpyInputAssessment> assessments = new ArrayList<>();
        for (int j=1;j<=slot;j++) slots.add(spySlot(j,asOf,assessments));
        for (Reading r : records) {
            if (r.symbol()!=Symbol.SPY || r.available().isAfter(asOf)) continue;
            Integer aligned = null;
            for (int j=1;j<=78 && r.interval()!=null;j++)
                if (end(day,j-1).equals(r.interval().start()) && end(day,j).equals(r.interval().end())) { aligned=j; break; }
            String reason = !day.date().equals(r.session()) ? "OTHER_SESSION"
                    : r.available().isAfter(cutoff(day,76)) ? "AFTER_FINAL_CUTOFF"
                    : aligned==null ? "INTERVAL_NOT_ALIGNED" : aligned>slot ? "SLOT_NOT_EVALUATED" : null;
            if (reason!=null) assessments.add(new SpyInputAssessment(r,aligned,reason));
        }
        return new SpyEvaluation(asOf,slots,assessments);
    }

    public List<Notice> spyNoticesAt(int slot) { return spyNoticesAt(slot,spyAt(slot)); }

    public List<Notice> spyNoticesAt(int slot,List<SpySlot> slots) {
        Instant c = cutoff(day, slot);
        requireVisibleThrough(c);
        List<Notice> notices = new ArrayList<>();
        for (Reading r : records) {
            if (r.symbol() != Symbol.SPY || r.available().isAfter(c) || !day.date().equals(r.session())) continue;
            if (r.available().isAfter(cutoff(day,76))) {
                notices.add(notice("SPY_AFTER_FINAL_CUTOFF",null,r));
                continue;
            }
            if (!eligible(r,Symbol.SPY,c,notices) || r.interval() == null) continue;
            for (int j = 1; j <= slot; j++) {
                if (!end(day,j-1).equals(r.interval().start()) || !end(day,j).equals(r.interval().end())) continue;
                if (r.available().isBefore(end(day,j))) notices.add(notice("SPY_PREMATURE",null,r));
                else if (!positiveInteger(r.value())) notices.add(notice("SPY_VOLUME_INVALID_RECORD",null,r));
                else {
                    SpySlot status = slots.get(j-1);
                    if (status.state() == SpyState.SPY_CONFLICT || (status.state() == SpyState.SPY_VALID
                            && !equalValue(status.volume(),r.value()))) notices.add(notice("SPY_VOLUME_CONFLICT",null,r));
                    if (status.decisiveAt() != null && r.available().isAfter(status.decisiveAt()) && r.revision() > 0)
                        notices.add(notice("SPY_VOLUME_REVISION_IGNORED",null,r));
                }
            }
        }
        return List.copyOf(notices);
    }

    private SpySlot spySlot(int slot, Instant c,List<SpyInputAssessment> trace) {
        Instant start = end(day, slot - 1), finish = end(day, slot);
        Instant finalCutoff = cutoff(day, 76);
        Instant limit = c.isBefore(finalCutoff) ? c : finalCutoff;
        List<Notice> ignored = new ArrayList<>();
        List<Reading> matching = records.stream().filter(r -> r.symbol() == Symbol.SPY
                && day.date().equals(r.session()) && r.interval() != null
                && start.equals(r.interval().start()) && finish.equals(r.interval().end())
                && !r.available().isAfter(limit)).toList();
        List<Reading> eligible = matching.stream().filter(r -> eligible(r, Symbol.SPY, limit, ignored)
                && r.semantics() == Semantics.INTERVAL && !r.available().isBefore(finish)).toList();
        List<Reading> valid = eligible.stream().filter(r -> positiveInteger(r.value()))
                .sorted(Comparator.comparing(Reading::available)).toList();
        Reading first = valid.isEmpty() ? null : valid.getFirst();
        boolean conflict = first!=null && valid.stream().anyMatch(r -> r.available().equals(first.available())
                && !equalValue(r.value(),first.value()));
        for (Reading reading : matching) {
            String status = !eligible.contains(reading) ? reading.semantics()!=Semantics.INTERVAL ? "WRONG_SEMANTICS"
                    : reading.available().isBefore(finish) ? "PREMATURE"
                    : "INELIGIBLE"
                    : !valid.contains(reading) ? "INVALID_VOLUME"
                    : reading.available().equals(first.available()) ? conflict ? "DECISIVE_CONFLICT" : "DECISIVE_VALID"
                    : equalValue(reading.value(),first.value()) ? "LATER_EQUAL_IGNORED" : "LATER_DIFFERENT_IGNORED";
            trace.add(new SpyInputAssessment(reading,slot,status));
        }
        if (valid.isEmpty()) {
            Pending reason = matching.isEmpty() ? Pending.NO_RECORD
                    : eligible.isEmpty() ? Pending.ONLY_INELIGIBLE : Pending.ONLY_INVALID;
            return new SpySlot(SpyState.SPY_PENDING, reason, null, null);
        }
        return new SpySlot(conflict ? SpyState.SPY_CONFLICT : SpyState.SPY_VALID, null,
                conflict ? null : first.value(), first.available());
    }

    public static boolean positiveInteger(BigDecimal value) {
        return value != null && value.signum() > 0 && value.stripTrailingZeros().scale() <= 0;
    }
}
