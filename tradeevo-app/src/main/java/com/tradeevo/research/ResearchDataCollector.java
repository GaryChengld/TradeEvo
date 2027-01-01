package com.tradeevo.research;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Supplier;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.observe.ExecutionObserver;

/**
 * Turns observed events into JSON lines, {@code {"seq":n,"type":...,"data":...}}, and hands each one to the writer
 * at once. It keeps no event. One collector belongs to one run. The first failure is remembered, so a run that
 * swallowed it still cannot be reported as fully recorded.
 */
public final class ResearchDataCollector implements ExecutionObserver {

    private final ObjectMapper mapper;
    private final ResearchDataWriter writer;
    private long sequence;
    private RuntimeException failure;

    public ResearchDataCollector(ObjectMapper mapper, ResearchDataWriter writer) {
        this.mapper = mapper.copy().disable(SerializationFeature.INDENT_OUTPUT)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        this.writer = writer;
    }

    @Override
    public void observe(String type, Supplier<?> data) {
        if (failure != null) {
            throw failure;
        }
        try {
            ObjectNode line = mapper.createObjectNode();
            line.put("seq", ++sequence);
            line.put("type", type);
            line.set("data", mapper.valueToTree(data.get()));
            writer.write(mapper.writeValueAsString(line));
        } catch (IOException e) {
            failure = new UncheckedIOException("Could not write research data", e);
            throw failure;
        } catch (RuntimeException e) {
            failure = e;
            throw e;
        }
    }

    /** What stopped the recording, or null. */
    public RuntimeException failure() {
        return failure;
    }
}
