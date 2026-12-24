package com.tradeevo.strategies.spxv002;

import java.io.IOException;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.execution.FillLedger.Fill;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalAtomicSimulator;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv002.TradingDecisions.EntryReference;

/**
 * The recorded entry history of one original session: what each entry-window check decided and what
 * happened to every entry order. EXP-V002-A replays it instead of selecting or filling entries again.
 * Nothing recorded after the entry (checks, exits, closing orders, outcomes) is read here.
 */
public record FixedEntry(Map<LocalTime,Check> checks, Map<Long,EntryOrder> orders) {
    public record Check(String reason, EntryReference selected) {}
    public record EntryOrder(Execution.Order order, Execution.Status status, Instant occurred, Instant available,
                             List<Fill<Leg>> fills, BigDecimal costs) {
        public EntryOrder { fills = List.copyOf(fills); }
    }
    /**
     * entry is null only in controlled fixtures that select their own synthetic entry. entryClock makes the replay
     * step the clock where the original entry orders did; EXP-V002-A ran without it.
     */
    public record Experiment(ExitArm arm, FixedEntry entry, String name, boolean entryClock) {
        public Experiment { Objects.requireNonNull(arm); Objects.requireNonNull(name); }
        public Experiment(ExitArm arm, FixedEntry entry) { this(arm,entry,"EXP-V002-A",false); }
    }

    public FixedEntry { checks = Map.copyOf(checks); orders = Map.copyOf(orders); }

    public static ObjectMapper mapper() {
        return new ObjectMapper().findAndRegisterModules()
                .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
                .setNodeFactory(com.fasterxml.jackson.databind.node.JsonNodeFactory.withExactBigDecimals(true));
    }

    /** session is an original sessions.jsonl row; decisions are that run's decisions.jsonl rows. */
    public static FixedEntry from(JsonNode session, List<JsonNode> decisions) throws IOException {
        ObjectMapper json = mapper();
        Map<LocalTime,Check> checks = new LinkedHashMap<>();
        for (JsonNode decision : decisions) {
            LocalTime nominal = LocalTime.parse(decision.required("nominal").asText());
            if (!"SEEK".equals(decision.path("lifecycleState").asText())
                    || nominal.isBefore(V002Session.FIRST_ENTRY) || nominal.isAfter(V002Session.LAST_ENTRY)) continue;
            JsonNode selected = decision.path("entry").path("selected");
            var check = new Check(decision.path("reason").isTextual() ? decision.path("reason").asText() : null,
                    selected.isObject() ? json.treeToValue(selected,EntryReference.class) : null);
            if (checks.put(nominal,check) != null) throw new IllegalArgumentException("Duplicate recorded check " + nominal);
        }
        Map<Long,EntryOrder> orders = new LinkedHashMap<>();
        JsonNode accounting = session.path("finalAccounting");
        Map<String,Fill<Leg>> fills = accounting.path("fills").isObject()
                ? json.readValue(json.writeValueAsString(accounting.get("fills")),new TypeReference<LinkedHashMap<String,Fill<Leg>>>() {})
                : Map.of();
        for (JsonNode row : accounting.path("orders")) {
            var order = json.treeToValue(row.required("order"),Execution.Order.class);
            if (order.action() != Execution.Action.SELL_LIMIT) continue;
            List<Fill<Leg>> own = new ArrayList<>();
            for (var leg : order.legs()) fills.values().stream()
                    .filter(f -> f.orderId() == order.id() && f.contract().equals(leg.leg())).forEach(own::add);
            if (row.required("finalAt").isNull() || !own.isEmpty() && own.size() != order.legs().size()
                    || own.isEmpty() && row.required("cancellationAt").isNull())
                throw new IllegalArgumentException("Recorded entry order is not a final atomic outcome: " + order.id());
            Instant occurred = own.isEmpty() ? Instant.parse(row.required("cancellationAt").asText()) : own.getFirst().occurred();
            orders.put(order.id(),new EntryOrder(order,own.isEmpty() ? Execution.Status.CANCELLED : Execution.Status.FILLED,
                    occurred,Instant.parse(row.required("finalAt").asText()),own,row.required("costs").decimalValue()));
        }
        return new FixedEntry(checks,orders);
    }

    /** Entry orders receive their recorded report; every other order goes to the simulator. */
    static final class Port implements Execution {
        private final FixedEntry entry;
        private final HistoricalAtomicSimulator simulator;
        private final Map<Long,EntryOrder> pending = new LinkedHashMap<>();
        private final java.util.Set<Long> entryIds = new java.util.HashSet<>();
        private long sequence;
        private final boolean entryClock;
        /** Per pending entry order, the steps it still adds before its report. */
        private final Map<Long,List<Instant>> wakes = new LinkedHashMap<>();

        Port(FixedEntry entry, HistoricalAtomicSimulator simulator, boolean entryClock) {
            this.entry = entry;
            this.simulator = simulator;
            this.entryClock = entryClock;
        }

        @Override public void submit(Order order) {
            if (order.action() != Action.SELL_LIMIT) {
                simulator.submit(order);
                return;
            }
            EntryOrder recorded = entry.orders().get(order.id());
            if (recorded == null || !same(recorded.order(),order))
                throw new IllegalStateException("Replayed entry order differs from the recorded order: " + order);
            entryIds.add(order.id());
            pending.put(order.id(),recorded);
            if (entryClock) wakes.put(order.id(),wakes(order,recorded));
        }

        private List<Instant> wakes(Order order, EntryOrder recorded) {
            var times = simulator.wakeTimes(order);
            List<Instant> out = new ArrayList<>();
            for (var time : times) {
                // An order cancelled before its first match is never matched, so that step does not occur.
                boolean firstMatch = times.size() == 2 && time.equals(times.getFirst());
                if (firstMatch && recorded.status() == Status.CANCELLED && recorded.occurred().isBefore(time)) continue;
                if (time.isBefore(recorded.available())) out.add(time);
            }
            return out;
        }

        @Override public void cancel(Order order, Instant requested) {
            // The recorded report already reflects the original cancellation of an entry order.
            if (order.action() != Action.SELL_LIMIT) simulator.cancel(order,requested);
        }

        Instant nextTime() {
            Instant next = simulator.nextTime();
            for (var order : pending.values())
                if (next == null || order.available().isBefore(next)) next = order.available();
            for (var times : wakes.values()) for (var time : times)
                if (next == null || time.isBefore(next)) next = time;
            return next;
        }

        List<Execution.Report> advanceTo(Instant target) {
            List<Execution.Report> reports = new ArrayList<>();
            for (var id : List.copyOf(pending.keySet())) {
                EntryOrder order = pending.get(id);
                if (order.available().isAfter(target)) continue;
                Map<Leg,Integer> quantities = new LinkedHashMap<>();
                for (var fill : order.fills()) quantities.put(fill.contract(),Math.abs(fill.quantity()));
                reports.add(new Report(++sequence,id,order.status(),order.occurred(),order.available(),
                        order.fills(),quantities,order.costs()));
                pending.remove(id);
                wakes.remove(id);
            }
            wakes.values().forEach(times -> times.removeIf(time -> !time.isAfter(target)));
            // One report sequence across both sources, as the single original simulator produced.
            for (var report : simulator.advanceTo(target)) reports.add(new Report(++sequence,report.orderId(),
                    report.status(),report.occurred(),report.available(),report.fills(),report.finalQuantities(),report.costs()));
            return reports;
        }

        void requireConsumed() {
            if (!entryIds.equals(entry.orders().keySet()) || !pending.isEmpty())
                throw new IllegalStateException("Recorded entry orders were not all replayed");
        }

        private static boolean same(Order a, Order b) {
            boolean credit = a.minimumCredit() == null ? b.minimumCredit() == null
                    : b.minimumCredit() != null && a.minimumCredit().compareTo(b.minimumCredit()) == 0;
            return credit && a.id() == b.id() && a.action() == b.action() && a.quantity() == b.quantity()
                    && a.pair().equals(b.pair()) && a.nominal().equals(b.nominal()) && a.submitted().equals(b.submitted())
                    && a.validUntil().equals(b.validUntil()) && a.legs().equals(b.legs());
        }
    }
}
