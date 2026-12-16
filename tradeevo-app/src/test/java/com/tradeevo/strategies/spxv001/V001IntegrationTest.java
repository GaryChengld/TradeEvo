package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.core.error.ConflictException;
import com.tradeevo.market.RadarsHistory;
import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.BlackScholesSpreadPricer;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.research.ExternalReportPath;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.Execution.Action;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.*;
import static com.tradeevo.strategies.spxv001.EntryEvaluation.Status.*;
import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static com.tradeevo.strategies.spxv001.SessionInputs.EXCHANGE;
import static com.tradeevo.strategies.spxv001.V001Session.State.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

class V001IntegrationTest {
    @Test
    void sameCanonicalRadarsPayloadRequiresCausalEvidenceAndProducesE1(@TempDir Path storeDir) throws Exception {
        var f = new ExampleFixture();
        f.e1Prices();
        var mapper = new ObjectMapper().findAndRegisterModules();
        var payload = mapper.createObjectNode();
        payload.put("timestamp", "2000-01-03 16:00 ET");
        var market = payload.putObject("market_data");
        var candleRows = market.putObject("spx").putArray("candles_5m");
        var points = market.putArray("other_indexes_history");
        List<RadarsV001Adapter.CandleEvidence> candleEvidence = new ArrayList<>();
        List<RadarsV001Adapter.VixEvidence> pointEvidence = new ArrayList<>();
        for (var event : f.bars) {
            var bar = (Delivery) event;
            var label = bar.end().atZone(EXCHANGE).toLocalTime().minusMinutes(5);
            candleRows.addObject().put("t", label.toString()).put("o", bar.open())
                    .put("h", bar.high()).put("l", bar.low()).put("c", bar.close()).putNull("vwap");
            candleEvidence.add(new RadarsV001Adapter.CandleEvidence(label, bar.end(), bar.available(), bar.usable()));
        }
        for (Vix vix : f.vix) {
            var label = vix.observed().atZone(EXCHANGE).toLocalTime();
            points.addObject().put("time", label.toString()).put("vix", vix.value());
            pointEvidence.add(new RadarsV001Adapter.VixEvidence(label, vix.observed(), vix.available(), vix.usable()));
        }

        var adapter = new RadarsV001Adapter();
        var raw = RadarsHistory.read(payload);
        assertThatThrownBy(() -> adapter.adapt(NORMAL, raw, List.of(), List.of(), List.of(), List.of(), List.of()))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("C1/C2");
        var history = adapter.adapt(NORMAL, raw, candleEvidence, pointEvidence, List.of(), f.listings, f.snapshots);
        var trace = new ArrayList<V001Session.Tick>();
        while (!f.session.nextDecision().isAfter(t("10:30"))) {
            trace.add(f.session.advance(history));
        }
        assertThat(trace.getLast().entry().primary()).isEqualTo(ENTER_PCS);

        String commit = "1234567890abcdef1234567890abcdef12345678";
        var store = new RunArtifactStore(storeDir, mapper);
        V001Diagnostics.save(store, "SYNTHETIC-001", commit, NORMAL, Source.MODEL, trace);
        var output = storeDir.resolve("runs/SYNTHETIC-001/artifacts/spx-0dte-credit-spread-2000-01-03-r5.json");
        var record = mapper.readTree(Files.readString(output));
        assertThat(record.path("implementationCommit").asText()).isEqualTo(commit);
        assertThat(record.path("sourceCommit").asText()).isEqualTo(V001Session.SOURCE_COMMIT);
        assertThat(record.path("pivotIndexBasis").asText()).isEqualTo("ONE_BASED_EXPECTED_SESSION_SLOT");
        var tick = record.path("ticks").get(trace.size() - 1);
        assertThat(tick.path("entry").path("steps").size()).isEqualTo(8);
        assertThat(tick.path("init_path").asText()).isEqualTo("BAR1");
        assertThat(tick.path("f").asInt()).isEqualTo(1);
        assertThat(tick.path("bar1Status").asText()).isEqualTo("VALID");
        assertThat(tick.path("bar2Status").asText()).isEqualTo("VALID");
        assertThatThrownBy(() -> V001Diagnostics.save(store, "SYNTHETIC-001", commit, NORMAL, Source.MODEL, trace))
                .isInstanceOf(ConflictException.class);
        assertThat(ExternalReportPath.analysis("another-strategy", "V007", "RUN-042"))
                .isEqualTo("strategies/another-strategy/versions/V007/reports/RUN-042-analysis.md");
        assertThatThrownBy(() -> ExternalReportPath.analysis("..", "V007", "RUN-042"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void closedSessionSchedulesNoEvaluations() {
        var f = new ExampleFixture(new CalendarDay(ExampleFixture.DATE, Day.CLOSED));
        assertThat(f.session.nextDecision()).isNull();
        assertThatThrownBy(() -> f.session.advance(history(f))).isInstanceOf(IllegalStateException.class);
        assertThat(f.submits).isEmpty();
    }

    @Test
    void availabilityFinalityExactDeadlineAndLateRevisionAudit() {
        var bars = new Bars(NORMAL, Duration.ofMinutes(10));
        var first = bar(1, 6000, 6002, 5998, 6000, 600);
        var revision = bar(1, 6000, 6002, 5998, 6001, 601);
        var late = bar(2, 6000, 6002, 5998, 6000, 601);
        var invalid = bar(3, 6000, 5999, 5998, 6000, 30);
        var corrected = bar(3, 6000, 6002, 5998, 6000, 60);
        var declared = new Missing(at("09:50"), at("09:50:40"));
        var declaredLate = bar(4, 6000, 6002, 5998, 6000, 50);
        var history = List.<BarEvent>of(first, revision, late, invalid, corrected, declared, declaredLate);
        bars.advance(t("09:40"), at("09:41"), history);
        assertThat(bars.checks()).extracting(BarCheck::status).containsExactly(BarStatus.PENDING, BarStatus.PENDING);
        bars.advance(t("09:45"), at("09:45"), history);
        assertThat(bars.checks()).extracting(BarCheck::status).containsExactly(BarStatus.VALID,
                BarStatus.PENDING, BarStatus.PENDING);
        bars.advance(t("09:50"), at("09:51"), history);
        assertThat(bars.checks()).extracting(BarCheck::status).containsExactly(BarStatus.VALID,
                BarStatus.MISSING, BarStatus.INVALID, BarStatus.MISSING);
        assertThat(bars.checks().getFirst().firstDelivery()).isEqualTo(first);
        assertThat(bars.prefix(0)).hasSize(1);
        assertThat(bars.exceptions()).extracting(BarException::flag).containsExactly(
                BarFlag.LATE_BAR, BarFlag.LATE_BAR, BarFlag.BAR_REVISION_IGNORED, BarFlag.LATE_BAR);
        bars.advance(t("09:55"), at("09:56"), history);
        assertThat(bars.exceptions()).hasSize(4);
    }

    @Test
    void latestVixUsesObservationThenArrivalAndHonorsCutoff() {
        var points = List.of(new Vix(14, at("10:20"), at("10:21"), true),
                new Vix(15, at("10:30"), at("10:30:30"), true),
                new Vix(16, at("10:30"), at("10:30:59"), true),
                new Vix(17, at("10:30"), at("10:31:01"), true),
                new Vix(18, at("10:30:59"), at("10:31"), false));
        assertThat(SessionInputs.vixAt(points, at("10:20"), at("10:31"), at("10:31"), false).value())
                .isEqualTo(16);
        assertThat(SessionInputs.vixAt(points, at("10:20"), at("10:20"), at("10:21"), true).value())
                .isEqualTo(14);
    }

    @Test
    void sameAvailabilityBarsPreferDeliveryDeduplicateAndRejectDifferentDeliveries() {
        var first = bar(1, 6000, 6002, 5998, 6000, 30);
        var declaration = new Missing(first.end(), first.available());
        var same = new Bars(NORMAL, Duration.ofMinutes(10));
        same.advance(t("09:35"), at("09:36"), List.of(declaration, first, first));
        assertThat(same.checks().getFirst().status()).isEqualTo(BarStatus.VALID);
        assertThat(same.exceptions()).isEmpty();

        var conflict = new Bars(NORMAL, Duration.ofMinutes(10));
        var other = bar(1, 6000, 6002, 5998, 6001, 30);
        conflict.advance(t("09:35"), at("09:36"), List.of(first, declaration, other));
        assertThat(conflict.checks().getFirst().status()).isEqualTo(BarStatus.INVALID);
        assertThat(conflict.exceptions()).extracting(BarException::flag).containsOnly(BarFlag.BAR_DELIVERY_CONFLICT);
        assertThatThrownBy(() -> same.advance(t("09:40"), at("09:41"), List.of(declaration, first, first, other)))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("event history changed");
        var incomplete = new Bars(NORMAL, Duration.ofMinutes(10));
        incomplete.advance(t("09:35"), at("09:36"), List.of());
        assertThatThrownBy(() -> incomplete.advance(t("09:40"), at("09:41"), List.of(first)))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("bar arrivals");
    }

    @Test
    void rulerUsesLatestArrivalAmongEarliestObservationsAndSkipsConflictedTime() {
        var f = new ExampleFixture();
        f.vix.add(new Vix(19, at("09:35"), at("09:35:59"), true));
        f.vix.add(new Vix(18, at("09:35"), at("09:35:59"), true));
        f.vix.add(new Vix(17, at("09:36"), at("09:36:50"), true));
        var tick = f.to("10:00");
        assertThat(tick.entry().ruler().vixReference().observed()).isEqualTo(at("09:36"));
        assertThat(tick.entry().ruler().vixReference().value()).isEqualTo(17);
        assertThat(tick.inputIssues()).contains(new V001Session.InputIssue(VIX_OBS_CONFLICT, at("09:35")));
        assertThat(f.to("10:10").entry().ruler()).isEqualTo(tick.entry().ruler());
    }

    @Test
    void valuationRejectsOutOfRangeBeforeRoundingAndLogsDirectLegDifference() {
        var a = at("10:30:30");
        var shortLeg = new Leg(SERIES, OptionType.PUT, E1_PAIR.shortStrike());
        var longLeg = new Leg(SERIES, OptionType.PUT, E1_PAIR.longStrike());
        var legs = Map.of(shortLeg, new Value(bd("3.10"), a, true), longLeg, new Value(bd("2.00"), a, true));
        var mixed = new Snapshot(at("10:30"), a, Source.MODEL, Map.of(E1_PAIR, new Value(bd("1.105"), a, true)), legs);
        assertThat(mixed.mark(E1_PAIR).points()).isEqualByComparingTo("1.11");
        assertThat(mixed.mark(E1_PAIR).comparison().legDerived()).isEqualByComparingTo("1.10");
        assertThat(mixed.mark(E1_PAIR).comparison().directMinusDerived()).isEqualByComparingTo("0.005");
        for (String value : List.of("-0.004", "10.004")) {
            var invalid = new Snapshot(at("10:30"), a, Source.MODEL, Map.of(E1_PAIR, new Value(bd(value), a, true)), legs);
            assertThat(invalid.mark(E1_PAIR)).isNull();
        }
        var negativeLeg = new Snapshot(at("10:30"), a, Source.MODEL, Map.of(),
                Map.of(shortLeg, new Value(bd("1"), a, true), longLeg, new Value(bd("-0.004"), a, true)));
        assertThat(negativeLeg.mark(E1_PAIR)).isNull();
    }

    @Test
    void sameSourceSnapshotConflictHasNoEarlierFallbackAndOtherSourceIsIgnored() {
        var f = new ExampleFixture();
        f.e1Prices();
        var original = f.snapshots.getLast();
        f.snapshots.add(new Snapshot(at("10:30"), original.completed(), Source.QUOTE, original.pairValues(), Map.of()));
        f.snapshots.add(new Snapshot(at("10:29"), at("10:30"), Source.MODEL, Map.of(), Map.of()));
        f.snapshots.add(new Snapshot(at("10:30"), original.completed(), Source.MODEL, original.pairValues(),
                Map.of(), "conflicting-provider-snapshot"));
        var tick = f.to("10:30");
        assertThat(tick.entry().primary()).isEqualTo(WAIT_NO_VALUATION);
        assertThat(tick.inputIssues()).containsExactly(new V001Session.InputIssue(VALUATION_SNAPSHOT_CONFLICT, at("10:30")));
    }

    @Test
    void activityVetoStillCalculatesSelectionAndAlignment() {
        var f = new ExampleFixture();
        f.bars.set(6, bar(7, 5998, 6046, 5997, 6044, 30));
        f.bars.set(7, bar(8, 6044, 6045, 5999, 6040, 30));
        f.bars.set(8, bar(9, 6040, 6041, 5993, 5994.5, 30));
        f.e1Prices();
        var d = f.to("10:30").entry();
        assertThat(d.primary()).isEqualTo(WAIT_ACTIVITY);
        assertThat(d.activity().ratio()).isGreaterThan(1.5);
        assertThat(d.steps().subList(5, 8)).allMatch(s -> s.status() == PASS);
    }

    @Test
    void candidateTieEmptyNoBandLegsAndZero() {
        var f = new ExampleFixture();
        f.prices("10:30", k -> k == 5940 ? "1.05" : k == 5945 ? "1.15" : "0.00");
        assertThat(f.to("10:30").entry().selected().pair()).isEqualTo(put(5940));
        var g = new ExampleFixture();
        g.prices("10:30", k -> "0.00");
        var gTick = g.to("10:30").entry();
        assertThat(gTick.primary()).isEqualTo(WAIT_NO_CONTRACT);
        assertThat(gTick.steps().get(6).detail()).isEqualTo("BAND");
        var empty = new ExampleFixture();
        empty.listings.clear();
        empty.listings.add(new Listing(SERIES, OptionType.PUT, Set.of(bd("5940")), at("09:30")));
        assertThat(empty.to("10:30").entry().steps().get(6).detail()).isEqualTo("EMPTY");
        assertThat(empty.trace.getLast().entry().optionScaleApplicability())
                .isEqualTo(EntryEvaluation.Applicability.NOT_APPLICABLE);

        var pair = put(5940);
        var arrival = at("10:30:30");
        var snapshot = new Snapshot(at("10:30"), arrival, Source.QUOTE, Map.of(), Map.of(
                new Leg(SERIES, OptionType.PUT, pair.shortStrike()), new Value(bd("1.498"), arrival, true),
                new Leg(SERIES, OptionType.PUT, pair.longStrike()), new Value(bd("0.4"), arrival, true)));
        assertThat(snapshot.mark(pair).points()).isEqualByComparingTo("1.10");
        assertThat(snapshot.mark(pair).source()).isEqualTo(Source.QUOTE);
        var late = new Snapshot(at("10:30:10"), arrival, Source.MODEL,
                Map.of(pair, new Value(bd("1.10"), at("10:31:01"), true)), Map.of());
        assertThat(Valuations.snapshotAt(List.of(snapshot, late), at("10:30"), at("10:31"),
                Duration.ofMinutes(5), Source.QUOTE).snapshot()).isEqualTo(snapshot);
        assertThat(Valuations.snapshotAt(List.of(snapshot, late), at("10:30"), at("10:31"),
                Duration.ofMinutes(5), Source.MODEL).snapshot().mark(pair)).isNull();
    }

    @Test
    void configuredTradeEvoPricerProvidesExplicitlyModeledValues() {
        var pricer = new BlackScholesSpreadPricer(new TimeParams(t("09:30"), t("16:00"), 252, 390),
                new BlackScholesParams(1, 0, 1, 1, 0, 0, 0, 0, 0, 0));
        var points = pricer.price(6001, 15.8, t("10:30"), SpreadDirection.BULL_PUT, 5940, 5930);
        var model = Valuations.modelSnapshot(pricer, 6001, 15.8, t("10:30"), List.of(E1_PAIR),
                at("10:30"), at("10:30:30"));
        var mark = model.mark(E1_PAIR);
        assertThat(mark.source()).isEqualTo(Source.MODEL);
        assertThat(mark.observed()).isEqualTo(at("10:30"));
        assertThat(mark.available()).isEqualTo(at("10:30:30"));
        assertThat(mark.points()).isEqualByComparingTo(BigDecimal.valueOf(points)
                .setScale(2, java.math.RoundingMode.HALF_UP));
    }

    @Test
    void mirroredBarsEnterCcsAndInverseCdfMatchesIndependentOracle() {
        var f = new ExampleFixture();
        for (int i = 0; i < f.bars.size(); i++) {
            var b = (Delivery) f.bars.get(i);
            f.bars.set(i, bar(i + 1, 12000 - b.open(), 12000 - b.low(), 12000 - b.high(), 12000 - b.close(), 30));
        }
        var o = at("10:30");
        var pairs = new java.util.HashMap<Pair, Value>();
        for (int strike = 6000; strike <= 6140; strike += 5) {
            var pair = new Pair(SERIES, SpreadDirection.BEAR_CALL, BigDecimal.valueOf(strike),
                    BigDecimal.valueOf(strike + 10));
            pairs.put(pair, new Value(bd(strike == 6060 ? "1.06" : "0.75"), o.plusSeconds(30), true));
        }
        f.snapshots.add(new Snapshot(o, o.plusSeconds(30), Source.MODEL, pairs, Map.of()));
        var entry = f.to("10:30").entry();
        assertThat(entry.primary()).isEqualTo(ENTER_CCS);
        assertThat(entry.ccs().intact()).isEqualTo(PASS);
        assertThat(entry.alignment().zEntry()).isCloseTo(1.2480848111275475, within(1e-6));
        assertThat(entry.alignment().zStop()).isCloseTo(0.7995009431329461, within(1e-6));
    }

    @Test
    void unresolvedOrderDoesNotResubmitAndCancelRaceKeepsActualFill() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.to("10:30");
        f.report(1, Execution.Status.WORKING, "10:35");
        var pending = f.to("10:35");
        assertThat(pending.after()).isEqualTo(ENTRY_PENDING);
        assertThat(pending.notes()).contains(new V001Session.Note(WAIT_ENTRY_PENDING, t("10:30")));
        assertThat(f.submits).hasSize(1);
        assertThat(f.cancels).hasSize(1);
        f.fill(1, "10:38", "1.15");
        var resolved = f.to("10:40");
        assertThat(resolved.after()).isEqualTo(IN_POSITION);
        assertThat(resolved.position().credit()).isEqualByComparingTo("1.15");
        assertThat(f.submits).hasSize(1);
    }

    @Test
    void noonOrderCanBeRejectedAtTwelveOhFive() {
        var f = new ExampleFixture();
        for (int index = 13; index <= 31; index++) {
            f.bars.add(bar(index, 6001, 6002, 5999, 6001, 30));
        }
        f.prices("12:00", strike -> strike == 5940 ? "1.06" : "0.75");
        assertThat(f.to("12:00").entry().primary()).isEqualTo(ENTER_PCS);
        assertThat(f.submits.getFirst().validUntil()).isEqualTo(at("12:06"));
        f.report(1, Execution.Status.REJECTED, "12:05");
        var rejected = f.until("12:05").getLast();
        assertThat(rejected.notes()).containsExactly(
                new V001Session.Note(WAIT_ENTRY_NOT_FILLED, t("12:00")),
                new V001Session.Note(NO_TRADE_WINDOW_EXPIRED, t("12:05")));
        assertThat(rejected.after()).isEqualTo(DONE_NO_TRADE);
        assertThat(f.submits).hasSize(1);
    }

    @Test
    void missingExitMarkKeepsExposureAndTimeExitStillSubmits() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.06");
        var unavailable = f.to("10:40");
        assertThat(unavailable.notes()).contains(new V001Session.Note(EXIT_CHECK_UNAVAILABLE, t("10:40")));
        assertThat(unavailable.after()).isEqualTo(IN_POSITION);
        var timeExit = f.to("15:45");
        assertThat(timeExit.exit().mark()).isNull();
        assertThat(timeExit.exit().trigger()).isEqualTo(EXIT_TIME);
        assertThat(f.submits.getLast().action()).isEqualTo(Action.BUY_TO_CLOSE);
    }

    @Test
    void stopOverridesTimeAndExitRetryDoesNotReevaluateTriggers() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.06");
        f.mark("15:45", E1_PAIR, "2.12");
        assertThat(f.to("15:45").exit().trigger()).isEqualTo(EXIT_STOP);
        f.mark("15:50", E1_PAIR, "0.01");
        f.report(2, Execution.Status.WORKING, "15:50");
        f.report(2, Execution.Status.CANCELLED, "15:51");
        var retry = f.until("15:51").getLast();
        assertThat(retry.exit()).isNull();
        assertThat(retry.after()).isEqualTo(EXIT_PENDING);
        assertThat(f.submits.getLast().action()).isEqualTo(Action.BUY_TO_CLOSE);
        f.fill(3, "15:52", "2.30");
        assertThat(f.until("15:52").getLast().closure().reason()).isEqualTo(EXIT_STOP);
    }
}
