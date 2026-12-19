package com.tradeevo.strategies.spxv002;

import java.lang.reflect.Array;
import java.lang.reflect.Modifier;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.*;
import java.util.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.*;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Valuations;

/**
 * Closed TradeEVO journal value codec. The sidecar preserves concrete domain record and map-key
 * identities independently of Jackson's display JSON. No class is loaded from persisted metadata.
 * Provider-specific opaque captures remain explicitly limited; this is not a provider wire codec.
 */
final class JournalTypedEvidence {
    record Node(String kind,String type,String value,List<String> fields,List<Node> children) {
        Node {
            fields = List.copyOf(fields);
            children = List.copyOf(children);
        }
    }
    private static final Map<String,Class<?>> TYPES = types();
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;

    private JournalTypedEvidence() {}

    private static Map<String,Class<?>> types() {
        Map<String,Class<?>> result = new HashMap<>();
        for (Class<?> owner : RecordedPayload.domainOwners()) {
            for (Class<?> type : owner.getDeclaredClasses())
                if ((type.isRecord() || type.isEnum()) && !Modifier.isPrivate(type.getModifiers()))
                    result.put(type.getTypeName(),type);
        }
        for (Class<?> type : List.of(Object.class,JsonNode.class,PriorLevels.class,FillLedger.Fill.class,
                SpreadDirection.class,OptionType.class,String.class,Boolean.class,Character.class,Byte.class,
                Short.class,Integer.class,Long.class,Float.class,Double.class,BigInteger.class,BigDecimal.class,
                Instant.class,Duration.class,LocalDate.class,LocalTime.class,LocalDateTime.class,OffsetDateTime.class,
                ZonedDateTime.class,ZoneOffset.class,ZoneId.class,OffsetTime.class,Period.class,Year.class,YearMonth.class,
                MonthDay.class,Number.class,Map.class,List.class,Set.class,UUID.class,boolean.class,char.class,byte.class,short.class,
                int.class,long.class,float.class,double.class)) result.put(type.getTypeName(),type);
        return Map.copyOf(result);
    }

    private static Node leaf(String kind,String type,String value) {
        return new Node(kind,type,value,List.of(),List.of());
    }

    static Node encode(Object value) {
        if (value == null) return leaf("NULL",null,null);
        Class<?> type = value.getClass();
        if (value instanceof JsonNode json) return encodeJson(json);
        if (value instanceof Map<?,?> map) {
            List<Node> children = new ArrayList<>();
            map.forEach((k,v) -> { children.add(encode(k)); children.add(encode(v)); });
            return new Node("MAP",null,null,List.of(),children);
        }
        if (value instanceof Collection<?> collection)
            return new Node(value instanceof Set<?> ? "SET" : "LIST",null,null,List.of(),
                    collection.stream().map(JournalTypedEvidence::encode).toList());
        if (type.isArray()) {
            List<Node> children = new ArrayList<>();
            for (int i=0;i<Array.getLength(value);i++) children.add(encode(Array.get(value,i)));
            return new Node("ARRAY",type.getComponentType().getTypeName(),null,List.of(),children);
        }
        if (value instanceof Enum<?> e)
            return leaf(TYPES.containsValue(e.getDeclaringClass()) ? "SCALAR" : "UNSUPPORTED",
                    e.getDeclaringClass().getTypeName(),e.name());
        if (value instanceof ZoneOffset offset)
            return leaf("SCALAR",ZoneOffset.class.getTypeName(),offset.getId());
        if (value instanceof ZoneId zone)
            return leaf("SCALAR",ZoneId.class.getTypeName(),zone.getId());
        if (TYPES.containsValue(type) && !type.isRecord() && type != Object.class)
            return leaf("SCALAR",type.getTypeName(),value.toString());
        if (RecordedPayload.trustedRecord(value) && TYPES.containsValue(type)) {
            List<String> fields = new ArrayList<>();
            List<Node> children = new ArrayList<>();
            try {
                for (var component : type.getRecordComponents()) {
                    fields.add(component.getName());
                    children.add(encode(component.getAccessor().invoke(value)));
                }
            } catch (ReflectiveOperationException failure) {
                return leaf("UNSUPPORTED",type.getTypeName(),"RECORD_ACCESS_FAILED");
            }
            return new Node("RECORD",type.getTypeName(),null,fields,children);
        }
        return leaf("UNSUPPORTED",type.getTypeName(),"UNKNOWN_CAPTURE_TYPE");
    }

    private static Node encodeJson(JsonNode json) {
        if (json instanceof POJONode pojo)
            return new Node("JSON_POJO",null,null,List.of(),List.of(encode(pojo.getPojo())));
        if (json.isObject()) {
            List<String> keys = new ArrayList<>();
            List<Node> children = new ArrayList<>();
            json.fields().forEachRemaining(e -> { keys.add(e.getKey()); children.add(encodeJson(e.getValue())); });
            return new Node("JSON_OBJECT",null,null,keys,children);
        }
        if (json.isArray()) {
            List<Node> children = new ArrayList<>();
            json.forEach(item -> children.add(encodeJson(item)));
            return new Node("JSON_ARRAY",null,null,List.of(),children);
        }
        if (json.isMissingNode()) return leaf("JSON_MISSING",null,null);
        if (json.isNull()) return leaf("JSON_NULL",null,null);
        if (json instanceof BinaryNode binary)
            return leaf("JSON_BINARY",null,Base64.getEncoder().encodeToString(binary.binaryValue()));
        Object scalar = json.isNumber() ? json.numberValue() : json.isBoolean() ? json.booleanValue() : json.textValue();
        if (scalar == null) return leaf("UNSUPPORTED",json.getClass().getName(),"UNKNOWN_JSON_NODE");
        return new Node("JSON_VALUE",null,null,List.of(),List.of(encode(scalar)));
    }

    static boolean supportsType(Class<?> type) {
        if (type.isArray()) return supportsType(type.getComponentType());
        return TYPES.containsValue(type) || JsonNode.class.isAssignableFrom(type)
                || type == Map.class || type == List.class || type == Set.class;
    }

    static boolean supported(Node node) {
        if (node==null || node.kind()==null) return false;
        boolean shape = switch (node.kind()) {
            case "NULL","JSON_NULL","JSON_MISSING","JSON_BINARY" -> node.children().isEmpty();
            case "SCALAR" -> knownType(node.type()) && node.children().isEmpty() && node.value()!=null;
            case "ARRAY" -> knownType(node.type());
            case "RECORD" -> knownType(node.type()) && type(node.type()).isRecord()
                    && node.fields().size()==node.children().size()
                    && node.fields().equals(Arrays.stream(type(node.type()).getRecordComponents()).map(c -> c.getName()).toList());
            case "MAP" -> node.children().size()%2==0;
            case "LIST","SET","JSON_ARRAY" -> true;
            case "JSON_OBJECT" -> node.fields().size()==node.children().size();
            case "JSON_VALUE","JSON_POJO" -> node.children().size()==1;
            default -> false;
        };
        return shape && node.children().stream().allMatch(JournalTypedEvidence::supported);
    }

    private static boolean knownType(String name) {
        return name!=null && (name.endsWith("[]") ? knownType(name.substring(0,name.length()-2)) : TYPES.containsKey(name));
    }

    static boolean canDecodeAs(Node node,Class<?> expected) {
        return switch (node.kind()) {
            case "MAP" -> expected.isAssignableFrom(Collections.unmodifiableMap(new LinkedHashMap<>()).getClass());
            case "LIST" -> expected.isAssignableFrom(Collections.unmodifiableList(new ArrayList<>()).getClass());
            case "SET" -> expected.isAssignableFrom(Collections.unmodifiableSet(new LinkedHashSet<>()).getClass());
            case "ARRAY" -> expected.isAssignableFrom(Array.newInstance(type(node.type()),0).getClass());
            case "RECORD","SCALAR" -> expected.isAssignableFrom(type(node.type()));
            case "JSON_OBJECT" -> expected.isAssignableFrom(ObjectNode.class);
            case "JSON_ARRAY" -> expected.isAssignableFrom(ArrayNode.class);
            case "JSON_BINARY" -> expected.isAssignableFrom(BinaryNode.class);
            case "JSON_POJO" -> expected.isAssignableFrom(POJONode.class);
            case "JSON_NULL" -> expected.isAssignableFrom(NullNode.class);
            case "JSON_MISSING" -> expected.isAssignableFrom(MissingNode.class);
            case "JSON_VALUE" -> expected.isInstance(jsonValue(decode(onlyChild(node))));
            default -> false;
        };
    }

    static boolean limited(Node node) {
        return node != null && (RecordedPayload.OpaqueCapture.class.getTypeName().equals(node.type())
                || RecordedPayload.ContainerCapture.class.getTypeName().equals(node.type())
                || node.children().stream().anyMatch(JournalTypedEvidence::limited));
    }

    static <T> T decode(Node node,Class<T> expected) {
        if (!supported(node)) throw new IllegalArgumentException("Unsupported captured journal shape");
        Object value = decode(node);
        if (!expected.isInstance(value)) throw new IllegalArgumentException("Decoded journal type differs");
        return expected.cast(value);
    }

    private static Object decode(Node node) {
        return switch (node.kind()) {
            case "NULL" -> null;
            case "SCALAR" -> scalar(node);
            case "LIST" -> Collections.unmodifiableList(new ArrayList<>(values(node)));
            case "SET" -> decodeSet(node);
            case "MAP" -> decodeMap(node);
            case "ARRAY" -> decodeArray(node);
            case "RECORD" -> decodeRecord(node);
            case "JSON_OBJECT" -> jsonObject(node);
            case "JSON_ARRAY" -> jsonArray(node);
            case "JSON_NULL" -> NullNode.getInstance();
            case "JSON_MISSING" -> MissingNode.getInstance();
            case "JSON_BINARY" -> BinaryNode.valueOf(Base64.getDecoder().decode(node.value()));
            case "JSON_POJO" -> new POJONode(decode(onlyChild(node)));
            case "JSON_VALUE" -> jsonValue(decode(onlyChild(node)));
            default -> throw new IllegalArgumentException("Unsupported journal kind: "+node.kind());
        };
    }

    private static List<Object> values(Node node) {
        return node.children().stream().map(JournalTypedEvidence::decode).toList();
    }

    private static Node onlyChild(Node node) {
        if (node.children().size()!=1) throw new IllegalArgumentException("Invalid journal child count");
        return node.children().getFirst();
    }

    private static Set<Object> decodeSet(Node node) {
        var result = new LinkedHashSet<>(values(node));
        if (result.size()!=node.children().size()) throw new IllegalArgumentException("Duplicate journal set element");
        return Collections.unmodifiableSet(result);
    }

    private static Map<Object,Object> decodeMap(Node node) {
        Map<Object,Object> result = new LinkedHashMap<>();
        if (node.children().size()%2!=0) throw new IllegalArgumentException("Missing journal map value");
        for (int i=0;i<node.children().size();i+=2) {
            Object key = decode(node.children().get(i));
            if (result.containsKey(key)) throw new IllegalArgumentException("Duplicate journal map key");
            result.put(key,decode(node.children().get(i+1)));
        }
        return Collections.unmodifiableMap(result);
    }

    private static Class<?> type(String name) {
        if (name!=null && name.endsWith("[]"))
            return Array.newInstance(type(name.substring(0,name.length()-2)),0).getClass();
        Class<?> type = TYPES.get(name);
        if (type == null) throw new IllegalArgumentException("Unsupported journal type: "+name);
        return type;
    }

    private static Object decodeArray(Node node) {
        Object array = Array.newInstance(type(node.type()),node.children().size());
        for (int i=0;i<node.children().size();i++) Array.set(array,i,decode(node.children().get(i)));
        return array;
    }

    private static Object decodeRecord(Node node) {
        Class<?> type = type(node.type());
        if (!type.isRecord()) throw new IllegalArgumentException("Journal type is not a record");
        var components = type.getRecordComponents();
        if (node.fields().size()!=components.length || node.children().size()!=components.length)
            throw new IllegalArgumentException("Incomplete journal record: "+node.type());
        Class<?>[] signature = new Class<?>[components.length];
        Object[] args = new Object[components.length];
        for (int i=0;i<components.length;i++) {
            if (!components[i].getName().equals(node.fields().get(i)))
                throw new IllegalArgumentException("Journal record component differs: "+node.type());
            signature[i] = components[i].getType();
            args[i] = decode(node.children().get(i));
            validate(components[i].getGenericType(),args[i]);
        }
        try {
            var constructor = type.getDeclaredConstructor(signature);
            if (!constructor.canAccess(null) && !constructor.trySetAccessible())
                throw new IllegalArgumentException("Journal record constructor unavailable");
            Object result = constructor.newInstance(args);
            if (result instanceof FillLedger.Fill<?> fill && !(fill.contract() instanceof Valuations.Leg))
                throw new IllegalArgumentException("Unsupported fill contract type");
            return result;
        } catch (ReflectiveOperationException failure) {
            throw new IllegalArgumentException("Journal record reconstruction failed: "+node.type(),failure);
        }
    }

    private static void validate(Type expected,Object value) {
        if (value == null) return;
        if (expected instanceof Class<?> cls && !cls.isPrimitive() && !cls.isInstance(value))
            throw new IllegalArgumentException("Journal component type differs: "+cls.getName());
        if (expected instanceof ParameterizedType p) {
            validate(p.getRawType(),value);
            if (value instanceof Map<?,?> map)
                map.forEach((k,v) -> { validate(p.getActualTypeArguments()[0],k); validate(p.getActualTypeArguments()[1],v); });
            else if (value instanceof Collection<?> items)
                items.forEach(item -> validate(p.getActualTypeArguments()[0],item));
        }
    }

    @SuppressWarnings({"unchecked","rawtypes"})
    private static Object scalar(Node node) {
        Class<?> type = type(node.type());
        String value = node.value();
        if (type.isEnum()) return Enum.valueOf((Class) type,value);
        if (type == String.class) return value;
        if (type == Boolean.class) {
            if (!"true".equals(value) && !"false".equals(value)) throw new IllegalArgumentException("Invalid boolean");
            return Boolean.valueOf(value);
        }
        if (type == Character.class && value.length()==1) return value.charAt(0);
        if (type == Byte.class) return Byte.valueOf(value);
        if (type == Short.class) return Short.valueOf(value);
        if (type == Integer.class) return Integer.valueOf(value);
        if (type == Long.class) return Long.valueOf(value);
        if (type == Float.class) return Float.valueOf(value);
        if (type == Double.class) return Double.valueOf(value);
        if (type == BigInteger.class) return new BigInteger(value);
        if (type == BigDecimal.class) return new BigDecimal(value);
        if (type == Instant.class) return Instant.parse(value);
        if (type == Duration.class) return Duration.parse(value);
        if (type == LocalDate.class) return LocalDate.parse(value);
        if (type == LocalTime.class) return LocalTime.parse(value);
        if (type == LocalDateTime.class) return LocalDateTime.parse(value);
        if (type == OffsetDateTime.class) return OffsetDateTime.parse(value);
        if (type == ZonedDateTime.class) return ZonedDateTime.parse(value);
        if (type == ZoneOffset.class) return ZoneOffset.of(value);
        if (type == ZoneId.class) return ZoneId.of(value);
        if (type == OffsetTime.class) return OffsetTime.parse(value);
        if (type == Period.class) return Period.parse(value);
        if (type == Year.class) return Year.parse(value);
        if (type == YearMonth.class) return YearMonth.parse(value);
        if (type == MonthDay.class) return MonthDay.parse(value);
        if (type == UUID.class) return UUID.fromString(value);
        throw new IllegalArgumentException("Unsupported journal scalar: "+node.type());
    }

    private static ObjectNode jsonObject(Node node) {
        ObjectNode result = JSON.objectNode();
        if (node.fields().size()!=node.children().size()) throw new IllegalArgumentException("Incomplete JSON object");
        for (int i=0;i<node.fields().size();i++) {
            String key = node.fields().get(i);
            if (result.has(key)) throw new IllegalArgumentException("Duplicate JSON field");
            result.set(key,(JsonNode) decode(node.children().get(i)));
        }
        return result;
    }

    private static ArrayNode jsonArray(Node node) {
        ArrayNode result = JSON.arrayNode();
        for (Node child : node.children()) result.add((JsonNode) decode(child));
        return result;
    }

    /** Publication-neutral display view; the typed sidecar is the reconstruction authority. */
    static JsonNode display(Node node) {
        return switch (node.kind()) {
            case "NULL","JSON_NULL","JSON_MISSING" -> NullNode.getInstance();
            case "SCALAR" -> {
                Object v=scalar(node);
                yield v instanceof Number || v instanceof Boolean || v instanceof String ? jsonValue(v) : JSON.textNode(node.value());
            }
            case "JSON_VALUE","JSON_POJO" -> display(onlyChild(node));
            case "JSON_BINARY" -> BinaryNode.valueOf(Base64.getDecoder().decode(node.value()));
            case "RECORD","JSON_OBJECT" -> {
                ObjectNode object=JSON.objectNode();
                for (int i=0;i<node.fields().size();i++) object.set(node.fields().get(i),display(node.children().get(i)));
                yield object;
            }
            case "ARRAY","LIST","SET","JSON_ARRAY" -> {
                ArrayNode array=JSON.arrayNode();
                node.children().forEach(child -> array.add(display(child)));
                yield array;
            }
            case "MAP" -> {
                ObjectNode object=JSON.objectNode();
                ArrayNode entries=JSON.arrayNode();
                boolean collision=false;
                for (int i=0;i<node.children().size();i+=2) {
                    JsonNode key=display(node.children().get(i)),value=display(node.children().get(i+1));
                    ObjectNode entry=JSON.objectNode();
                    entry.set("key",key);
                    entry.set("value",value);
                    entries.add(entry);
                    String label=key.isTextual()?key.asText():key.toString();
                    collision |= object.has(label) || key.isNull();
                    object.set(label,value);
                }
                yield collision?entries:object;
            }
            default -> JSON.objectNode().put("captureStatus","UNSUPPORTED").put("type",node.type()).put("detail",node.value());
        };
    }

    private static JsonNode jsonValue(Object value) {
        if (value instanceof String v) return JSON.textNode(v);
        if (value instanceof Boolean v) return JSON.booleanNode(v);
        if (value instanceof Short v) return JSON.numberNode(v);
        if (value instanceof Integer v) return JSON.numberNode(v);
        if (value instanceof Long v) return JSON.numberNode(v);
        if (value instanceof BigInteger v) return JSON.numberNode(v);
        if (value instanceof BigDecimal v) return DecimalNode.valueOf(v);
        if (value instanceof Float v) return JSON.numberNode(v);
        if (value instanceof Double v) return JSON.numberNode(v);
        throw new IllegalArgumentException("Unsupported journal JSON value");
    }
}
