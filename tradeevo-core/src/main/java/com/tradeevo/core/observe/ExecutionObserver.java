package com.tradeevo.core.observe;

import java.util.function.Supplier;

/**
 * Read-only observation of a strategy execution. Strategies report what happened; what is collected and where it
 * goes is decided by whoever supplies the observer.
 *
 * <p>The data is passed as a supplier so that an event nobody wants is never built. An observer that wants the data
 * must call the supplier during {@link #observe}, on the calling thread: it reads the execution state of that moment.
 * What the supplier returns must be a value the observer cannot use to change the execution.
 */
@FunctionalInterface
public interface ExecutionObserver {

    /** Ignores every event and never builds its data. */
    ExecutionObserver NONE = (type, data) -> {
    };

    /**
     * @param type short name of the kind of event, chosen by the strategy
     * @param data builds the event's data; call it only if the event is wanted
     */
    void observe(String type, Supplier<?> data);
}
