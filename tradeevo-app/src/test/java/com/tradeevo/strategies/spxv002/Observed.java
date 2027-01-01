package com.tradeevo.strategies.spxv002;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

import com.tradeevo.core.observe.ExecutionObserver;

/** Test observer that keeps what the session reports. */
final class Observed implements ExecutionObserver {
    private final List<String> types = new ArrayList<>();
    private final List<Object> data = new ArrayList<>();

    @Override
    public void observe(String type, Supplier<?> payload) {
        types.add(type);
        data.add(payload.get());
    }

    List<String> types() {
        return types;
    }

    List<Object> data() {
        return data;
    }

    <T> List<T> all(Class<T> kind) {
        return data.stream().filter(kind::isInstance).map(kind::cast).toList();
    }
}
