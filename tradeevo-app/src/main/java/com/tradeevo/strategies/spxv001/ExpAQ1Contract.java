package com.tradeevo.strategies.spxv001;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The frozen normative documents of EXP-V002-A-Q1, by exact commit and Git blob. They are bound into the register
 * digest, the authorization record, every stage manifest and receipt, every comparison row and the population.
 */
final class ExpAQ1Contract {
    static final String PARENT_COMMIT = ExpAQ1Plan.PROTOCOL_COMMIT;
    static final String PARENT_BLOB = "255574ff4ee995d9de0e20ebbc9bb198128e4c8d";
    static final String C1_COMMIT = "f070ff260daa17db26819f20d5598b322bd4cddc";
    static final String C1_BLOB = "96ce42b173ab974eb7ef670c5da838a29824e781";
    static final String REGISTER_REVISION = "003";

    private ExpAQ1Contract() {}

    /** Field names are those of the authorization record, the manifests and the receipts. */
    static Map<String, String> identity() {
        var out = new LinkedHashMap<String, String>();
        out.put("protocolCommit", PARENT_COMMIT);
        out.put("protocolBlob", PARENT_BLOB);
        out.put("supplementCommit", C1_COMMIT);
        out.put("supplementBlob", C1_BLOB);
        return out;
    }
}
