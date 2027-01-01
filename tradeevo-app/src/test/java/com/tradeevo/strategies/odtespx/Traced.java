package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.util.List;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataCoverage;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;

/** Runs with an observer and, for assertions only, puts the observed decisions at {@code details.trace}. */
final class Traced {

    private Traced() {
    }

    static RunRecord run(StrategyEngine engine, StrategyConfig config, List<DataFile> files, RunMode mode,
            LocalDate from, LocalDate to) {
        ArrayNode decisions = JsonNodeFactory.instance.arrayNode();
        RunRecord r = engine.run(config, new DataSet(files, DataCoverage.NONE), mode, from, to, (type, data) -> {
            if ("decision".equals(type)) {
                decisions.add((ObjectNode) data.get());
            }
        });
        if (r.details() == null) {
            return r;
        }
        ObjectNode details = (ObjectNode) r.details().deepCopy();
        details.set("trace", decisions);
        return new RunRecord(r.runId(), r.status(), r.mode(), r.strategy(), r.startDate(), r.endDate(), r.dataDates(),
                r.metrics(), details, r.warnings(), r.error(), r.startedAt(), r.finishedAt(), r.ruleStats(),
                r.manifest());
    }
}
