package com.tradeevo.strategies.spxv001;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The frozen normative documents of EXP-V002-A-Q1 (parent, C1, C2 and C3), by exact commit and Git blob. They are bound into the register
 * digest, the authorization record, every stage manifest and receipt, every comparison row and the population.
 */
final class ExpAQ1Contract {
    static final String PARENT_COMMIT = ExpAQ1Plan.PROTOCOL_COMMIT;
    static final String PARENT_BLOB = "255574ff4ee995d9de0e20ebbc9bb198128e4c8d";
    static final String C1_COMMIT = "f070ff260daa17db26819f20d5598b322bd4cddc";
    static final String C1_BLOB = "96ce42b173ab974eb7ef670c5da838a29824e781";
    static final String C2_COMMIT = "2f70379e7be67795fbb7e46210f97acc6b7d9057";
    static final String C2_BLOB = "9487d94209316e287bb509e22e2827e23c51b74e";
    static final String C3_COMMIT = "8e53dd21da7bfd46e79d37f477bed24f02d1e388";
    static final String C3_BLOB = "68899a9512e303beb5ff021af9b7f3d6244de809";
    static final String REGISTER_REVISION = "007";

    private ExpAQ1Contract() {}

    /** Field names are those of the authorization record, the manifests and the receipts. */
    static Map<String, String> identity() {
        var out = new LinkedHashMap<String, String>();
        out.put("protocolCommit", PARENT_COMMIT);
        out.put("protocolBlob", PARENT_BLOB);
        out.put("supplementCommit", C1_COMMIT);
        out.put("supplementBlob", C1_BLOB);
        out.put("evidenceSupplementCommit", C2_COMMIT);
        out.put("evidenceSupplementBlob", C2_BLOB);
        out.put("clockSupplementCommit", C3_COMMIT);
        out.put("clockSupplementBlob", C3_BLOB);
        return out;
    }
}
