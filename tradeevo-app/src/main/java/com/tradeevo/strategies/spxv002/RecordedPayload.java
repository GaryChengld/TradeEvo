package com.tradeevo.strategies.spxv002;

import java.lang.reflect.Array;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.BinaryNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.POJONode;

/** Defensive copies for raw source payload containers. Domain value records retain their own typed copies. */
final class RecordedPayload {
    /** An unrecognized provider object is preserved as a detached representation, not a typed domain value. */
    record OpaqueCapture(String originalType, JsonNode representation, String captureStatus) {
        OpaqueCapture { representation = representation == null ? null : copyJson(representation); }
        @Override public JsonNode representation() { return representation == null ? null : copyJson(representation); }
    }

    private RecordedPayload() {}

    static Object copy(Object value) {
        if (value == null) return null;
        if (value instanceof JsonNode json) return copyJson(json);
        if (value instanceof List<?> list) {
            List<Object> result = new ArrayList<>(list.size());
            list.forEach(item -> result.add(copy(item)));
            return Collections.unmodifiableList(result);
        }
        if (value instanceof Set<?> set) {
            Set<Object> result = new LinkedHashSet<>();
            set.forEach(item -> result.add(copy(item)));
            return Collections.unmodifiableSet(result);
        }
        if (value instanceof Map<?,?> map) {
            Map<Object,Object> result = new LinkedHashMap<>();
            map.forEach((key,item) -> result.put(copy(key),copy(item)));
            return Collections.unmodifiableMap(result);
        }
        if (value.getClass().isArray()) {
            int length = Array.getLength(value);
            Class<?> component = value.getClass().getComponentType();
            if (component.isPrimitive()) {
                Object result = Array.newInstance(component,length);
                System.arraycopy(value,0,result,0,length);
                return result;
            }
            Object[] items = new Object[length];
            for (int i = 0; i < length; i++) items[i] = copy(Array.get(value,i));
            if (java.util.Arrays.stream(items).anyMatch(item -> item != null && !component.isInstance(item))) return items;
            Object result = Array.newInstance(component,length);
            System.arraycopy(items,0,result,0,length);
            return result;
        }
        if (value instanceof String || value instanceof Boolean || value instanceof Character || value instanceof Enum<?>
                || value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long
                || value instanceof Float || value instanceof Double || value instanceof java.math.BigDecimal
                || value instanceof java.math.BigInteger || value instanceof java.time.temporal.TemporalAccessor
                || value instanceof java.time.Duration || value instanceof java.time.Period || value instanceof java.util.UUID)
            return value;
        String type = value.getClass().getName();
        if (value.getClass().isRecord() && (type.startsWith("com.tradeevo.strategies.spxv001.")
                || type.startsWith("com.tradeevo.strategies.spxv002.")
                || type.startsWith("com.tradeevo.execution.FillLedger$"))) return value;
        try {
            JsonNode encoded = new com.fasterxml.jackson.databind.ObjectMapper().findAndRegisterModules().valueToTree(value);
            return new OpaqueCapture(type,encoded,"DETACHED_JSON_REPRESENTATION");
        } catch (IllegalArgumentException failure) {
            return new OpaqueCapture(type,null,"UNSERIALIZABLE_ORIGINAL");
        }
    }

    static JsonNode copyJson(JsonNode node) {
        if (node.isObject()) {
            var result = JsonNodeFactory.instance.objectNode();
            node.fields().forEachRemaining(entry -> result.set(entry.getKey(),copyJson(entry.getValue())));
            return result;
        }
        if (node.isArray()) {
            var result = JsonNodeFactory.instance.arrayNode();
            node.forEach(item -> result.add(copyJson(item)));
            return result;
        }
        if (node instanceof BinaryNode binary) return BinaryNode.valueOf(binary.binaryValue().clone());
        if (node instanceof POJONode pojo) return new POJONode(copy(pojo.getPojo()));
        return node.deepCopy();
    }
}
