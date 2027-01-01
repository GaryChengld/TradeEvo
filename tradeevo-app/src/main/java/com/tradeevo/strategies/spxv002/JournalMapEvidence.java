package com.tradeevo.strategies.spxv002;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Preserve structured map keys alongside ordinary JSON, whose object keys are strings. */
final class JournalMapEvidence {
    record Entry(Object key,Object value,String keyType,String valueType) {
        Entry(Object key,Object value) { this(key,value,key == null ? null : key.getClass().getName(),value == null ? null : value.getClass().getName()); }
        Entry { key = RecordedPayload.copy(key); value = RecordedPayload.copy(value); }
        @Override public Object key() { return RecordedPayload.copy(key); }
        @Override public Object value() { return RecordedPayload.copy(value); }
    }
    record KeyedMap(String path,List<Entry> entries) {
        KeyedMap { entries = List.copyOf(entries); }
    }

    private JournalMapEvidence() {}

    static List<KeyedMap> from(Object input) {
        List<KeyedMap> result = new ArrayList<>();
        collect(input,"input",result);
        return List.copyOf(result);
    }

    private static void collect(Object value,String path,List<KeyedMap> result) {
        if (value == null || value instanceof com.fasterxml.jackson.databind.JsonNode) return;
        if (value instanceof Map<?,?> map) {
            if (map.keySet().stream().anyMatch(JournalMapEvidence::domainKey)) {
                result.add(new KeyedMap(path,map.entrySet().stream()
                        .map(e -> new Entry(e.getKey(),e.getValue())).toList()));
            }
            int index = 0;
            for (var entry : map.entrySet()) collect(entry.getValue(),path+".entries["+index++ +"].value",result);
        } else if (value instanceof Iterable<?> items) {
            int index = 0;
            for (Object item : items) collect(item,path+"["+index++ +"]",result);
        } else if (value.getClass().isArray()) {
            for (int i = 0; i < java.lang.reflect.Array.getLength(value); i++)
                collect(java.lang.reflect.Array.get(value,i),path+"["+i+"]",result);
        } else if (RecordedPayload.trustedRecord(value)) {
            for (var component : value.getClass().getRecordComponents()) {
                try {
                    collect(component.getAccessor().invoke(value),path+"."+component.getName(),result);
                } catch (ReflectiveOperationException failure) {
                    throw new IllegalStateException("Could not retain structured journal map at "+path,failure);
                }
            }
        }
    }

    private static boolean domainKey(Object key) {
        return key != null && supportsDomainKey(key.getClass());
    }

    static boolean supportsDomainKey(Class<?> type) {
        return type == com.tradeevo.strategies.spxv001.Valuations.Pair.class
                || type == com.tradeevo.strategies.spxv001.Valuations.Leg.class
                || type == V002Inputs.Identity.class || type == V002Inputs.NativeKey.class;
    }
}
