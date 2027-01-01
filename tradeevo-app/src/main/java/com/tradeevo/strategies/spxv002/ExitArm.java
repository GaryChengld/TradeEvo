package com.tradeevo.strategies.spxv002;

import com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason;

/** EXP-V002-A research-only ablation arms. A session without an arm runs the frozen r5 exit stack. */
public enum ExitArm {
    A0_CONTROL, A1_NO_R2, A2_NO_HARVEST, A3_HOLD;

    /** True when the arm disables an otherwise met condition. A1 keeps the 15:50 deep break. */
    public boolean suppresses(ExitReason rule, boolean lateHold) {
        return switch (this) {
            case A0_CONTROL -> false;
            case A1_NO_R2 -> rule == ExitReason.EXIT_DEEP_BREAK && !lateHold;
            case A2_NO_HARVEST -> rule == ExitReason.EXIT_HARVEST;
            case A3_HOLD -> true;
        };
    }
}
