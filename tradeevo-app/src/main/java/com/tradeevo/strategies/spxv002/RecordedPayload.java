package com.tradeevo.strategies.spxv002;

import java.lang.reflect.Array;
import java.util.ArrayList;
import java.util.Collections;
import java.util.IdentityHashMap;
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
    /** Explicit detached representation where Java container identity cannot be retained. */
    record ContainerCapture(String originalType, String captureStatus, List<Object> elements) {
        public ContainerCapture { elements = copyElements(elements); }
        @Override public List<Object> elements() { return copyElements(elements); }
    }
    record CapturedEntry(Object key,Object value) {
        public CapturedEntry { key = copy(key); value = copy(value); }
        @Override public Object key() { return copy(key); }
        @Override public Object value() { return copy(value); }
    }

    private RecordedPayload() {}

    static Object copy(Object value) {
        return copy(value,new IdentityHashMap<>());
    }

    @SuppressWarnings("unchecked")
    private static List<Object> copyElements(List<Object> elements) {
        return (List<Object>) copy(elements);
    }

    private static Object copy(Object value,IdentityHashMap<Object,Boolean> active) {
        if (value == null) return null;
        if (active.put(value,Boolean.TRUE) != null)
            return new OpaqueCapture(value.getClass().getName(),null,"CYCLIC_REFERENCE_NOT_LOSSLESS");
        try {
            if (value instanceof JsonNode json) return copyJsonContent(json,active);
            if (value instanceof List<?> list) {
                List<Object> result = new ArrayList<>(list.size());
                list.forEach(item -> result.add(copy(item,active)));
                return Collections.unmodifiableList(result);
            }
            if (value instanceof Set<?> set) {
                if (set instanceof java.util.SortedSet<?> sorted && sorted.comparator() != null
                        || set.stream().anyMatch(item -> !stableKey(item)) || new LinkedHashSet<>(set).size() != set.size()) {
                    List<Object> items = new ArrayList<>();
                    set.forEach(item -> items.add(copy(item,active)));
                    return new ContainerCapture(value.getClass().getName(),"SET_ELEMENT_IDENTITY_NOT_RETAINED",items);
                }
                Set<Object> result = new LinkedHashSet<>();
                set.forEach(item -> result.add(copy(item,active)));
                return Collections.unmodifiableSet(result);
            }
            if (value instanceof Map<?,?> map) {
                if (map instanceof IdentityHashMap<?,?>
                        || map instanceof java.util.SortedMap<?,?> sorted && sorted.comparator() != null
                        || map.keySet().stream().anyMatch(key -> !stableKey(key))
                        || new LinkedHashSet<>(map.keySet()).size() != map.size()) {
                    List<Object> entries = new ArrayList<>();
                    map.forEach((key,item) -> entries.add(new CapturedEntry(copy(key,active),copy(item,active))));
                    return new ContainerCapture(value.getClass().getName(),"MAP_KEY_IDENTITY_NOT_RETAINED",entries);
                }
                Map<Object,Object> result = new LinkedHashMap<>();
                map.forEach((key,item) -> result.put(copy(key,active),copy(item,active)));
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
                for (int i = 0; i < length; i++) items[i] = copy(Array.get(value,i),active);
                if (java.util.Arrays.stream(items).anyMatch(item -> item != null && !component.isInstance(item)))
                    return new ContainerCapture(value.getClass().getName(),"ARRAY_COMPONENT_TYPE_NOT_RETAINED",java.util.Arrays.asList(items));
                Object result = Array.newInstance(component,length);
                System.arraycopy(items,0,result,0,length);
                return result;
            }
            if (scalar(value)) return value;
            if (trustedRecord(value)) return value;
            String type = value.getClass().getName();
            try {
                JsonNode encoded = new com.fasterxml.jackson.databind.ObjectMapper().findAndRegisterModules().valueToTree(value);
                return new OpaqueCapture(type,encoded,"DETACHED_JSON_REPRESENTATION");
            } catch (IllegalArgumentException | StackOverflowError failure) {
                return new OpaqueCapture(type,null,"UNSERIALIZABLE_ORIGINAL");
            }
        } finally {
            active.remove(value);
        }
    }

    private static boolean scalar(Object value) {
        return value instanceof String || value instanceof Boolean || value instanceof Character
                || value instanceof Enum<?> e && e.getDeclaringClass().getPackageName().startsWith("com.tradeevo.")
                || value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long
                || value instanceof Float || value instanceof Double || value.getClass() == java.math.BigDecimal.class
                || value.getClass() == java.math.BigInteger.class || value.getClass().getPackageName().equals("java.time")
                || value instanceof java.util.UUID;
    }

    static boolean stableKey(Object value) {
        return value == null || scalar(value) || value instanceof V002Inputs.NativeKey
                || value instanceof V002Inputs.Identity || value instanceof com.tradeevo.strategies.spxv001.Valuations.Leg
                || value instanceof com.tradeevo.strategies.spxv001.Valuations.Pair;
    }

    private static final Set<Class<?>> TRUSTED_OWNERS = Set.of(V002Session.class,V002Journal.class,V002Inputs.class,
            ControlledRun.class,HistoricalRun.class,SourceEnvelope.class,HistoricalObservations.class,ForwardObservations.class,TradingDecisions.class,
            PressureEvidence.class,Vwap.class,RetracementDiagnostics.class,RecordedPayload.class,
            com.tradeevo.strategies.spxv001.SessionInputs.class,com.tradeevo.strategies.spxv001.Valuations.class,
            com.tradeevo.strategies.spxv001.Execution.class,com.tradeevo.strategies.spxv001.V001Session.class,
            com.tradeevo.strategies.spxv001.EntryEvaluation.class,com.tradeevo.market.CausalSwings.class,
            com.tradeevo.market.MarketStructure.class,com.tradeevo.strategies.spxv001.HistoricalRunConfig.class,
            com.tradeevo.strategies.spxv001.HistoricalModelValuation.class);

    static Set<Class<?>> domainOwners() { return TRUSTED_OWNERS; }

    static boolean trustedRecord(Object value) {
        if (value instanceof com.tradeevo.execution.FillLedger.Fill<?> fill)
            return fill.contract() instanceof com.tradeevo.strategies.spxv001.Valuations.Leg;
        Class<?> owner = value.getClass().getEnclosingClass();
        return value instanceof PriorLevels || value instanceof com.tradeevo.strategies.spxv001.HistoricalRunConfig
                || value instanceof com.tradeevo.pricing.TimeParams || value instanceof com.tradeevo.pricing.BlackScholesParams
                || value.getClass().isRecord() && owner != null
                && TRUSTED_OWNERS.contains(owner);
    }

    static JsonNode copyJson(JsonNode node) {
        Object result = copy(node);
        return result instanceof JsonNode json ? json : new POJONode(result);
    }

    private static JsonNode copyJsonContent(JsonNode node,IdentityHashMap<Object,Boolean> active) {
        if (node.isObject()) {
            var result = JsonNodeFactory.instance.objectNode();
            node.fields().forEachRemaining(entry -> result.set(entry.getKey(),asJson(copy(entry.getValue(),active))));
            return customJsonContainer(node,result);
        }
        if (node.isArray()) {
            var result = JsonNodeFactory.instance.arrayNode();
            node.forEach(item -> result.add(asJson(copy(item,active))));
            return customJsonContainer(node,result);
        }
        if (node instanceof BinaryNode binary) return BinaryNode.valueOf(binary.binaryValue().clone());
        if (node instanceof POJONode pojo) return new POJONode(copy(pojo.getPojo(),active));
        if (node.getClass().getPackageName().equals("com.fasterxml.jackson.databind.node"))
            return node.deepCopy();
        // Custom leaf nodes may return themselves from deepCopy while retaining mutable provider state.
        // Retain only an explicitly limited detached representation; do not expose the provider object.
        return new POJONode(new OpaqueCapture(node.getClass().getName(),null,"CUSTOM_JSON_LEAF_NOT_LOSSLESS"));
    }

    private static JsonNode customJsonContainer(JsonNode source,JsonNode detached) {
        return source.getClass().getPackageName().equals("com.fasterxml.jackson.databind.node") ? detached
                : new POJONode(new OpaqueCapture(source.getClass().getName(),detached,"CUSTOM_JSON_CONTAINER_NOT_LOSSLESS"));
    }

    private static JsonNode asJson(Object value) {
        return value instanceof JsonNode json ? json : new POJONode(value);
    }
}
