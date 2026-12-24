package com.tradeevo.strategies.spxv002;

import java.util.EnumSet;
import java.util.List;
import java.util.Set;

/** Describes required evidence. Presence of a category alone cannot establish completeness. */
public final class ReplayPrerequisites {
    public enum Mode { A, B1, B2 }
    public record Assessment(Mode mode, Set<V002Journal.Requirement> required,
                             Set<V002Journal.Requirement> notEstablished,
                             boolean independentlyCheckPriorConstruction) {
        public Assessment {
            required = Set.copyOf(required);
            notEstablished = Set.copyOf(notEstablished);
        }
    }
    private ReplayPrerequisites() {}

    public static Assessment assess(Mode mode, Set<V002Journal.Requirement> establishedComplete,
                                    boolean priorFinalityRecordsEstablished) {
        var required = switch (mode) {
            case A -> EnumSet.of(V002Journal.Requirement.R5,V002Journal.Requirement.R6,V002Journal.Requirement.R7,
                    V002Journal.Requirement.R9,V002Journal.Requirement.R11);
            case B1 -> EnumSet.of(V002Journal.Requirement.R1,V002Journal.Requirement.R2,V002Journal.Requirement.R3,
                    V002Journal.Requirement.R4,V002Journal.Requirement.R5,V002Journal.Requirement.R6,
                    V002Journal.Requirement.R7,V002Journal.Requirement.R9,V002Journal.Requirement.R11);
            case B2 -> EnumSet.allOf(V002Journal.Requirement.class);
        };
        var missing = EnumSet.copyOf(required);
        missing.removeAll(establishedComplete);
        return new Assessment(mode,required,missing,mode != Mode.A && priorFinalityRecordsEstablished
                && !missing.contains(V002Journal.Requirement.R11));
    }
}
