package com.tradeevo.strategies.spxv001;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.stream.Stream;

import com.tradeevo.strategies.spxv002.ExitArm;

/** EXP-V002-A-Q1 identities and the approved S2 execution plan (frozen protocol sections 9, 11 and 14). */
final class ExpAQ1Plan {
    static final String EXPERIMENT = "EXP-V002-A-Q1";
    static final String PROTOCOL_COMMIT = "315132933291399117f3a63cafeb405ebceacbbc";
    static final String CLASSIFICATION = "RETROSPECTIVE_CONTROLLED_HISTORICAL_MODEL_EXPERIMENT; NOT_INDEPENDENT_VALIDATION";
    /** G1a: input-only lifecycle preflight. It starts no strategy session. */
    static final String PREFLIGHT_AUTHORIZATION = "EXP_V002_A_Q1_LIFECYCLE_PREFLIGHT_AUTHORIZED";
    /** G1b: required inside the authorization record of every historical stage. None has been issued. */
    static final String EXECUTION_AUTHORIZATION = "EXP_V002_A_Q1_HISTORICAL_EXECUTION_AUTHORIZED";

    static final List<LocalDate> AFFECTED = dates("04-06", "05-04", "06-10", "06-16", "06-29");
    static final List<LocalDate> VERIFICATION = dates("04-01", "04-09", "04-13", "04-16", "04-17", "04-24", "04-28",
            "04-29", "05-15", "07-08");
    static final List<ExitArm> TREATMENTS = List.of(ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST, ExitArm.A3_HOLD);

    /** Executable stages. G6b is decided while G6A runs, G6d while G6C runs. */
    enum Stage { G5, G6A, G6C, G7 }

    record Unit(Stage stage, ExitArm arm, LocalDate date) {
        String identity() { return stage + "/" + arm + "/" + date; }
    }

    private ExpAQ1Plan() {}

    static List<Unit> units() {
        List<Unit> units = new ArrayList<>();
        Stream.concat(AFFECTED.stream(), VERIFICATION.stream()).sorted()
                .forEach(date -> units.add(new Unit(Stage.G5, ExitArm.A0_CONTROL, date)));
        for (var arm : TREATMENTS) for (var date : VERIFICATION) units.add(new Unit(Stage.G6A, arm, date));
        units.add(new Unit(Stage.G6C, ExitArm.A1_NO_R2, date("05-15")));
        units.add(new Unit(Stage.G6C, ExitArm.A2_NO_HARVEST, date("04-24")));
        units.add(new Unit(Stage.G6C, ExitArm.A3_HOLD, date("04-09")));
        for (var arm : TREATMENTS) for (var date : AFFECTED) units.add(new Unit(Stage.G7, arm, date));
        return List.copyOf(units);
    }

    static List<Unit> units(Stage stage) {
        return units().stream().filter(u -> u.stage() == stage).toList();
    }

    /** Refuses anything that is not exactly the approved units of one stage: no addition, omission or repeat. */
    static void requireApproved(Stage stage, List<Unit> requested) {
        if (requested.size() != new HashSet<>(requested).size())
            throw new IllegalArgumentException("Duplicate unit in stage " + stage);
        if (!new HashSet<>(requested).equals(new HashSet<>(units(stage))))
            throw new IllegalArgumentException("Stage " + stage + " must run exactly its approved units; S3 and S4 are not approved");
    }

    private static List<LocalDate> dates(String... days) {
        return Stream.of(days).map(ExpAQ1Plan::date).toList();
    }

    private static LocalDate date(String day) {
        return LocalDate.parse("2026-" + day);
    }
}
