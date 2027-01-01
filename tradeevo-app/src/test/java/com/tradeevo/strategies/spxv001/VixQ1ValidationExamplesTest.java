package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.current;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.rows;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.statuses;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

import org.junit.jupiter.api.Test;

/** Frozen VIX-Q1 policy (StrategyResearch 8c911d9d) section 5, groups A and B. */
class VixQ1ValidationExamplesTest {
    private static List<Vix> qualified(List<Vix> raw) { return VixQ1.apply(raw); }

    /** Each boundary value is tried alone, from the stated reference. */
    private static void boundary(String reference, String value, String expected) {
        assertThat(statuses(rows("10:54=" + reference, "10:59=" + value))).as(value)
                .isEqualTo("ACCEPTED," + expected);
    }

    private static VixQ1.Selection at11(List<Vix> raw) {
        return VixQ1.explain(raw, at("10:50"), at("11:01"), at("11:01"), false);
    }

    @Test void A1() {
        var raw = rows("10:54=16.00", "10:59=16.10");
        assertThat(statuses(raw)).isEqualTo("ACCEPTED,ACCEPTED");
        assertThat(current(qualified(raw), "11:00")).isEqualTo(16.10);
    }
    @Test void A2() {
        boundary("7.00", "5.01", "ACCEPTED");
        boundary("7.00", "5.00", "ACCEPTED");
        boundary("7.00", "4.99", "OUT_OF_RANGE");
    }
    @Test void A3() {
        boundary("90.00", "99.99", "ACCEPTED");
        boundary("90.00", "100.00", "ACCEPTED");
        boundary("90.00", "100.01", "OUT_OF_RANGE");
    }
    @Test void A4() {
        for (String bad : List.of("142.0", "1.0")) {
            var raw = rows("10:54=16.00", "10:59=" + bad);
            assertThat(statuses(raw)).isEqualTo("ACCEPTED,OUT_OF_RANGE");
            assertThat(current(qualified(raw), "11:00")).isEqualTo(16.00);
        }
    }
    @Test void A5() {
        boundary("16.00", "23.99", "ACCEPTED");
        boundary("16.00", "24.00", "ACCEPTED");
        boundary("16.00", "24.01", "JUMP");
    }
    @Test void A6() {
        boundary("16.00", "8.01", "ACCEPTED");
        boundary("16.00", "8.00", "ACCEPTED");
        boundary("16.00", "7.99", "JUMP");
    }
    @Test void A7() {
        assertThat(statuses(rows("10:54=16.00", "10:55=66.0", "10:56=16.05"))).isEqualTo("ACCEPTED,JUMP,ACCEPTED");
    }
    @Test void A8() {
        var raw = rows("10:44=16.00", "10:45=30.00", "10:46=30.20", "10:47=30.10", "10:48=30.30");
        assertThat(statuses(raw)).isEqualTo("ACCEPTED,JUMP,NEW_LEVEL,ACCEPTED,ACCEPTED");
        assertThat(qualified(raw).get(1).usable()).isFalse();
        assertThat(VixQ1.qualify(raw).get(2).candidateOrdinal()).isEqualTo(1);
    }
    @Test void A9() {
        assertThat(statuses(rows("10:54=16.00", "10:55=66.0", "10:56=142.0", "10:57=1.0", "10:58=16.05")))
                .isEqualTo("ACCEPTED,JUMP,OUT_OF_RANGE,OUT_OF_RANGE,ACCEPTED");
    }
    @Test void A10() {
        assertThat(statuses(rows("10:44=16.00", "10:45=66.00", "10:46=66.20", "10:47=66.10", "10:48=66.30")))
                .isEqualTo("ACCEPTED,JUMP,NEW_LEVEL,ACCEPTED,ACCEPTED");
    }
    @Test void A11() {
        assertThat(statuses(rows("09:30=35.00"))).isEqualTo("ACCEPTED");
        assertThat(statuses(rows("09:30=4.00", "09:35=16.00"))).isEqualTo("OUT_OF_RANGE,ACCEPTED");
    }
    @Test void A12() {
        // One run per session: a new list starts with no reference, so 16.00 is not compared with 40.00.
        assertThat(statuses(rows("15:55=40.00"))).isEqualTo("ACCEPTED");
        assertThat(statuses(rows("09:30=16.00"))).isEqualTo("ACCEPTED");
    }
    @Test void A13() {
        assertThat(statuses(rows("10:54=66.0", "10:55=16.00", "10:56=16.05"))).isEqualTo("ACCEPTED,JUMP,NEW_LEVEL");
    }
    @Test void A14() {
        assertThat(statuses(rows("10:54=16.00", "10:55=30.00", "10:56=-", "10:57=30.20")))
                .isEqualTo("ACCEPTED,JUMP,MISSING,NEW_LEVEL");
    }
    @Test void A15() {
        assertThat(statuses(rows("10:54=16.00", "10:55=30.00", "10:56=142.0", "10:57=30.20")))
                .isEqualTo("ACCEPTED,JUMP,OUT_OF_RANGE,NEW_LEVEL");
    }
    @Test void A16() {
        assertThat(statuses(rows("10:54=16.00", "10:55=30.00", "10:56=16.10", "10:57=30.20")))
                .isEqualTo("ACCEPTED,JUMP,ACCEPTED,JUMP");
    }
    @Test void A17() {
        assertThat(statuses(rows("10:54=16.00", "10:55=30.00", "10:56=66.0", "10:57=30.20", "10:58=30.10")))
                .isEqualTo("ACCEPTED,JUMP,JUMP,JUMP,NEW_LEVEL");
    }
    @Test void A18() {
        var raw = rows("09:40=16.00", "13:00=30.00", "14:30=30.10");
        assertThat(statuses(raw)).isEqualTo("ACCEPTED,JUMP,NEW_LEVEL");
        assertThat(current(qualified(raw), "13:05")).isNull();
        assertThat(current(qualified(raw), "14:35")).isEqualTo(30.10);
    }

    @Test void B1() {
        var selection = at11(rows("10:54=16.00", "10:59=66.0"));
        assertThat(selection.selected().value()).isEqualTo(16.00);
        assertThat(selection.selected().observed()).isEqualTo(at("10:54"));
        assertThat(selection.ageSeconds()).isEqualTo(360);
        assertThat(selection.outcome()).isEqualTo(VixQ1.Outcome.FALLBACK);
        assertThat(selection.skipped()).singleElement()
                .satisfies(row -> assertThat(row.status()).isEqualTo(VixQ1.Status.JUMP));
    }
    @Test void B2() {
        assertThat(current(qualified(rows("10:51=16.00", "10:55=66.0", "10:59=142.0")), "11:00")).isEqualTo(16.00);
    }
    @Test void B3() {
        assertThat(current(qualified(rows("10:51=16.00", "10:54=-", "10:59=66.0")), "11:00")).isEqualTo(16.00);
    }
    @Test void B4() {
        assertThat(current(qualified(rows("10:50=16.00", "10:59=66.0")), "11:00")).isEqualTo(16.00);
    }
    @Test void B5() {
        var raw = rows("10:49=16.00", "10:59=66.0");
        assertThat(current(qualified(raw), "11:00")).isNull();
        assertThat(VixQ1.qualify(raw).get(1).comparedWith()).isEqualTo(16.00);
        assertThat(at11(raw).outcome()).isEqualTo(VixQ1.Outcome.UNAVAILABLE);
    }
    @Test void B6() {
        assertThat(current(qualified(rows("10:59=142.0")), "11:00")).isNull();
    }

    private static Vix row(String label, double value, int availableAfterSeconds) {
        return new Vix(value, at(label), at(label).plusSeconds(availableAfterSeconds), true);
    }

    @Test void B7() {
        var same = List.of(row("10:58", 16.00, 90), row("10:59", 16.10, 90), row("10:59", 16.10, 90));
        assertThat(current(qualified(same), "11:00")).isEqualTo(16.10);
        var revised = List.of(row("10:58", 16.00, 90), row("10:59", 16.10, 80), row("10:59", 16.15, 100));
        assertThat(current(qualified(revised), "11:00")).isEqualTo(16.15);
    }
    @Test void B8() {
        for (boolean swapped : new boolean[] {false, true}) {
            var raw = List.of(row("10:58", 16.05, 90), row("10:59", swapped ? 16.20 : 16.10, 90),
                    row("10:59", swapped ? 16.10 : 16.20, 90));
            assertThat(VixQ1.qualify(raw)).extracting(VixQ1.Row::status).containsOnly(VixQ1.Status.ACCEPTED);
            var conflicts = new ArrayList<Instant>();
            var selected = SessionInputs.vixAt(qualified(raw), at("10:50"), at("11:01"), at("11:01"), false,
                    conflicts::add);
            assertThat(conflicts).containsExactly(at("10:59"));
            assertThat(selected.value()).isEqualTo(16.05);
        }
    }
    @Test void B9() {
        for (boolean swapped : new boolean[] {false, true}) {
            var raw = List.of(row("10:58", 16.00, 90), row("10:59", swapped ? 66.0 : 16.10, 90),
                    row("10:59", swapped ? 16.10 : 66.0, 90));
            var conflicts = new ArrayList<Instant>();
            var selected = SessionInputs.vixAt(qualified(raw), at("10:50"), at("11:01"), at("11:01"), false,
                    conflicts::add);
            assertThat(conflicts).isEmpty();
            assertThat(selected.value()).isEqualTo(16.10);
        }
    }
    @Test void B10() {
        var prepared = VixQ1SessionDay.prepare(Map.of("10:59", 16.10, "11:00", 16.20), VixInputPolicy.VIX_Q1);
        assertThat(prepared.history().vix()).extracting(Vix::available)
                .containsExactly(at("10:59").plusSeconds(90), at("11:00").plusSeconds(90));
        assertThat(current(prepared.history().vix(), "11:00")).isEqualTo(16.10);
    }
}
