package com.tradeevo.strategies.spxv002;

import java.lang.reflect.Array;
import java.lang.reflect.Modifier;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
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
            // Preserve malformed persisted shape for an explicit assessment, rather than failing in Jackson.
            fields = fields == null ? null : Collections.unmodifiableList(new ArrayList<>(fields));
            children = children == null ? null : Collections.unmodifiableList(new ArrayList<>(children));
        }
    }
    enum ShapeStatus { RECOGNIZED, MALFORMED, UNSUPPORTED }
    enum DecodeStatus { RECONSTRUCTABLE, CAPTURE_LIMITED, INCOMPATIBLE_TYPE, MALFORMED, UNSUPPORTED }
    record Assessment(DecodeStatus status,Object value,String detail) {
        boolean reconstructableAs(Class<?> expected) {
            return (status==DecodeStatus.RECONSTRUCTABLE || status==DecodeStatus.CAPTURE_LIMITED)
                    && expected.isInstance(value);
        }
    }

    private static final Set<Class<?>> SCALARS = Set.of(String.class,Boolean.class,Character.class,
            Byte.class,Short.class,Integer.class,Long.class,Float.class,Double.class,BigInteger.class,BigDecimal.class,
            Instant.class,Duration.class,LocalDate.class,LocalTime.class,LocalDateTime.class,OffsetDateTime.class,
            ZonedDateTime.class,ZoneOffset.class,ZoneId.class,OffsetTime.class,Period.class,Year.class,YearMonth.class,
            MonthDay.class,UUID.class);
    private static final Map<Class<?>,Class<?>> BOXED = Map.of(boolean.class,Boolean.class,char.class,Character.class,
            byte.class,Byte.class,short.class,Short.class,int.class,Integer.class,long.class,Long.class,
            float.class,Float.class,double.class,Double.class);
    private static final Set<Class<?>> JSON_TYPES = Set.of(JsonNode.class,ObjectNode.class,ArrayNode.class,
            BinaryNode.class,POJONode.class,NullNode.class,MissingNode.class,TextNode.class,BooleanNode.class,
            ShortNode.class,IntNode.class,LongNode.class,BigIntegerNode.class,DecimalNode.class,FloatNode.class,DoubleNode.class,
            ValueNode.class,NumericNode.class,ContainerNode.class);
    private static final Map<String,Class<?>> TYPES = types();
    private static final JsonNodeFactory JSON = JsonNodeFactory.instance;

    private JournalTypedEvidence() {}

    private static Map<String,Class<?>> types() {
        Map<String,Class<?>> result = new HashMap<>();
        for (Class<?> owner : RecordedPayload.domainOwners()) {
            for (Class<?> type : owner.getDeclaredClasses())
                if ((type.isRecord() || type.isEnum()) && !Modifier.isPrivate(type.getModifiers())
                        && (Modifier.isPublic(type.getModifiers()) || type.getPackageName().equals(JournalTypedEvidence.class.getPackageName()))
                        && type != V002Journal.StoredRecord.class && type != V002Journal.StoredMapEntry.class
                        && type != V002Journal.StoredKeyedMap.class)
                    result.put(type.getTypeName(),type);
        }
        for (Class<?> type : SCALARS) result.put(type.getTypeName(),type);
        for (Class<?> type : BOXED.keySet()) result.put(type.getTypeName(),type);
        for (Class<?> type : JSON_TYPES) result.put(type.getTypeName(),type);
        for (Class<?> type : List.of(Object.class,PriorLevels.class,FillLedger.Fill.class,SpreadDirection.class,
                com.tradeevo.strategies.spxv001.HistoricalRunConfig.class,
                com.tradeevo.pricing.TimeParams.class,com.tradeevo.pricing.BlackScholesParams.class,
                OptionType.class,Number.class,Map.class,List.class,Set.class,Collection.class,
                com.tradeevo.strategies.spxv001.Execution.Event.class,
                com.tradeevo.strategies.spxv001.SessionInputs.BarEvent.class))
            result.put(type.getTypeName(),type);
        return Map.copyOf(result);
    }

    static boolean supportsScalarType(Class<?> type) {
        return type!=null && (SCALARS.contains(type) || type.isEnum() && TYPES.containsValue(type));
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
        if (supportsScalarType(type))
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

    /** Recognized component declaration, not a promise about an arbitrary value of that type. */
    static boolean supportsType(Class<?> type) {
        return type!=null && (type.isArray() ? supportsType(type.getComponentType()) : TYPES.containsValue(type));
    }

    static ShapeStatus shapeStatus(Node node) {
        if (node==null || node.kind()==null || node.fields()==null || node.children()==null
                || node.fields().stream().anyMatch(Objects::isNull) || node.children().stream().anyMatch(Objects::isNull))
            return ShapeStatus.MALFORMED;
        String kind=node.kind();
        if ("UNSUPPORTED".equals(kind)) return ShapeStatus.UNSUPPORTED;
        boolean hasType=node.type()!=null, hasValue=node.value()!=null;
        boolean emptyFields=node.fields().isEmpty(), emptyChildren=node.children().isEmpty();
        ShapeStatus local=switch (kind) {
            case "NULL","JSON_NULL","JSON_MISSING" -> shape(!hasType && !hasValue && emptyFields && emptyChildren);
            case "JSON_BINARY" -> shape(!hasType && hasValue && emptyFields && emptyChildren);
            case "SCALAR" -> !hasType || !hasValue || !emptyFields || !emptyChildren ? ShapeStatus.MALFORMED
                    : !knownType(node.type()) ? ShapeStatus.UNSUPPORTED : shape(supportsScalarType(TYPES.get(node.type())));
            case "ARRAY" -> !hasType || hasValue || !emptyFields ? ShapeStatus.MALFORMED
                    : !knownType(node.type()) ? ShapeStatus.UNSUPPORTED : ShapeStatus.RECOGNIZED;
            case "RECORD" -> !hasType || hasValue ? ShapeStatus.MALFORMED : !knownType(node.type()) ? ShapeStatus.UNSUPPORTED
                    : shape(TYPES.containsKey(node.type()) && TYPES.get(node.type()).isRecord() && node.fields().size()==node.children().size()
                            && node.fields().equals(Arrays.stream(TYPES.get(node.type()).getRecordComponents()).map(c -> c.getName()).toList()));
            case "MAP" -> shape(!hasType && !hasValue && emptyFields && node.children().size()%2==0);
            case "LIST","SET" -> shape(!hasType && !hasValue && emptyFields);
            case "JSON_ARRAY" -> shape(!hasType && !hasValue && emptyFields && node.children().stream().allMatch(JournalTypedEvidence::jsonKind));
            case "JSON_OBJECT" -> shape(!hasType && !hasValue && node.fields().size()==node.children().size()
                    && new HashSet<>(node.fields()).size()==node.fields().size()
                    && node.children().stream().allMatch(JournalTypedEvidence::jsonKind));
            case "JSON_VALUE" -> shape(!hasType && !hasValue && emptyFields && node.children().size()==1
                    && "SCALAR".equals(node.children().getFirst().kind()));
            case "JSON_POJO" -> shape(!hasType && !hasValue && emptyFields && node.children().size()==1);
            default -> ShapeStatus.UNSUPPORTED;
        };
        if (local!=ShapeStatus.RECOGNIZED) return local;
        ShapeStatus result=ShapeStatus.RECOGNIZED;
        for (Node child : node.children()) {
            var childStatus=shapeStatus(child);
            if (childStatus==ShapeStatus.MALFORMED) return childStatus;
            if (childStatus==ShapeStatus.UNSUPPORTED) result=childStatus;
        }
        return result;
    }

    private static ShapeStatus shape(boolean correct) {
        return correct ? ShapeStatus.RECOGNIZED : ShapeStatus.MALFORMED;
    }

    private static boolean jsonKind(Node node) {
        return node.kind()!=null && node.kind().startsWith("JSON_");
    }

    private static boolean knownType(String name) {
        if (name==null) return false;
        int dimensions=0;
        while (name.endsWith("[]")) {
            if (++dimensions>255) return false;
            name=name.substring(0,name.length()-2);
        }
        return TYPES.containsKey(name);
    }

    /** Actual semantic assessment, including construction of the captured value without trading evaluation. */
    static Assessment assess(Node node,Class<?> expected) {
        Objects.requireNonNull(expected);
        try {
            var shape=shapeStatus(node);
            if (shape==ShapeStatus.MALFORMED) return new Assessment(DecodeStatus.MALFORMED,null,"Malformed journal shape");
            if (shape==ShapeStatus.UNSUPPORTED) return new Assessment(DecodeStatus.UNSUPPORTED,null,"Unsupported journal shape or type");
            Object value=decode(node);
            if (!expected.isInstance(value)) {
                if (captureTypeDiffers(value,expected))
                    return new Assessment(DecodeStatus.CAPTURE_LIMITED,value,"Original concrete representation not retained");
                return new Assessment(DecodeStatus.INCOMPATIBLE_TYPE,value,"Decoded journal type differs");
            }
            return new Assessment(limited(node) ? DecodeStatus.CAPTURE_LIMITED : DecodeStatus.RECONSTRUCTABLE,value,null);
        } catch (RuntimeException | StackOverflowError failure) {
            return new Assessment(DecodeStatus.MALFORMED,null,failure.getClass().getSimpleName()+": "+failure.getMessage());
        }
    }

    private static boolean captureTypeDiffers(Object value,Class<?> expected) {
        if (value instanceof RecordedPayload.OpaqueCapture opaque)
            return expected.getName().equals(opaque.originalType());
        if (value instanceof RecordedPayload.ContainerCapture container)
            return expected.getName().equals(container.originalType());
        if (value instanceof POJONode pojo && pojo.getPojo() instanceof RecordedPayload.OpaqueCapture opaque)
            return expected.getName().equals(opaque.originalType());
        return value instanceof Map<?,?> && Map.class.isAssignableFrom(expected)
                || value instanceof List<?> && List.class.isAssignableFrom(expected)
                || value instanceof Set<?> && Set.class.isAssignableFrom(expected);
    }

    /** Semantic support includes a valid, explicitly capture-limited representation. */
    static boolean supported(Node node) { return assess(node,Object.class).reconstructableAs(Object.class); }

    static boolean canDecodeAs(Node node,Class<?> expected) { return assess(node,expected).reconstructableAs(expected); }

    static boolean limited(Node node) {
        return node != null && (RecordedPayload.OpaqueCapture.class.getTypeName().equals(node.type())
                || RecordedPayload.ContainerCapture.class.getTypeName().equals(node.type())
                || node.children()!=null && node.children().stream().anyMatch(JournalTypedEvidence::limited));
    }

    static <T> T decode(Node node,Class<T> expected) {
        var assessment=assess(node,expected);
        if (!assessment.reconstructableAs(expected))
            throw new IllegalArgumentException("Journal reconstruction "+assessment.status()+": "+assessment.detail());
        return expected.cast(assessment.value());
    }

    /** Locate a domain map in the authoritative graph using the established journal map path. */
    static <K,V> Map<K,V> decodeMapAt(Node root,String path,Class<K> keyType,Class<V> valueType) {
        decode(root,Object.class);
        Node map=findMap(root,"input",path);
        if (map==null) throw new IllegalArgumentException("Missing typed journal map: "+path);
        Map<K,V> result=new LinkedHashMap<>();
        var decoded=decodeMap(map);
        for (var entry : decoded.entrySet()) {
            if (entry.getKey()==null || !keyType.isInstance(entry.getKey())
                    || entry.getValue()!=null && !valueType.isInstance(entry.getValue()))
                throw new IllegalArgumentException("Typed journal map component differs: "+path);
            result.put(keyType.cast(entry.getKey()),valueType.cast(entry.getValue()));
        }
        return Collections.unmodifiableMap(result);
    }

    private static Node findMap(Node node,String current,String requested) {
        if ("MAP".equals(node.kind()) && current.equals(requested)) return node;
        if (!requested.startsWith(current+".") && !requested.startsWith(current+"[")) return null;
        List<Node> children=node.children();
        for (int i=0;i<children.size();i++) {
            String childPath;
            if ("RECORD".equals(node.kind())) childPath=current+"."+node.fields().get(i);
            else if ("MAP".equals(node.kind())) {
                if (i%2==0) continue;
                childPath=current+".entries["+(i/2)+"].value";
            } else if ("LIST".equals(node.kind()) || "SET".equals(node.kind()) || "ARRAY".equals(node.kind()))
                childPath=current+"["+i+"]";
            else continue;
            Node found=findMap(children.get(i),childPath,requested);
            if (found!=null) return found;
        }
        return null;
    }

    private static Object decode(Node node) {
        return switch (node.kind()) {
            case "NULL" -> null;
            case "SCALAR" -> strictScalar(node);
            case "LIST" -> Collections.unmodifiableList(new ArrayList<>(values(node)));
            case "SET" -> decodeSet(node);
            case "MAP" -> decodeMap(node);
            case "ARRAY" -> decodeArray(node);
            case "RECORD" -> decodeRecord(node);
            case "JSON_OBJECT" -> jsonObject(node);
            case "JSON_ARRAY" -> jsonArray(node);
            case "JSON_NULL" -> NullNode.getInstance();
            case "JSON_MISSING" -> MissingNode.getInstance();
            case "JSON_BINARY" -> BinaryNode.valueOf(binary(node.value()));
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
        var items=values(node);
        if (items.stream().anyMatch(item -> !RecordedPayload.stableKey(item)))
            throw new IllegalArgumentException("Unsupported set element identity");
        var result = new LinkedHashSet<>(items);
        if (result.size()!=node.children().size()) throw new IllegalArgumentException("Duplicate journal set element");
        return Collections.unmodifiableSet(result);
    }

    private static Map<Object,Object> decodeMap(Node node) {
        Map<Object,Object> result = new LinkedHashMap<>();
        if (node.children().size()%2!=0) throw new IllegalArgumentException("Missing journal map value");
        for (int i=0;i<node.children().size();i+=2) {
            Object key = decode(node.children().get(i));
            if (!RecordedPayload.stableKey(key)) throw new IllegalArgumentException("Unsupported map key identity");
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
        Class<?> component=type(node.type());
        Object array = Array.newInstance(component,node.children().size());
        for (int i=0;i<node.children().size();i++) {
            Object item=decode(node.children().get(i));
            validate(component,item);
            Array.set(array,i,item);
        }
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
            // Constructor normalization is already reflected in an originally encoded record.
            // A persisted component that changes again is not an exact reconstruction.
            for (int i=0;i<components.length;i++)
                if (!sameComponent(args[i],components[i].getAccessor().invoke(result)))
                    throw new IllegalArgumentException("Journal constructor changed recorded component: "+components[i].getName());
            return result;
        } catch (ReflectiveOperationException failure) {
            Throwable detail=failure instanceof java.lang.reflect.InvocationTargetException invocation && invocation.getCause()!=null
                    ? invocation.getCause() : failure;
            throw new IllegalArgumentException("Journal record reconstruction failed: "+node.type()+" ("+
                    detail.getClass().getSimpleName()+": "+detail.getMessage()+")",failure);
        }
    }

    private static boolean sameComponent(Object before,Object after) {
        if (before==after) return true;
        if (before==null || after==null) return false;
        if (before instanceof JsonNode a && after instanceof JsonNode b) return encodeJson(a).equals(encodeJson(b));
        if (before.getClass().isArray()) {
            if (before.getClass()!=after.getClass() || Array.getLength(before)!=Array.getLength(after)) return false;
            for (int i=0;i<Array.getLength(before);i++)
                if (!sameComponent(Array.get(before,i),Array.get(after,i))) return false;
            return true;
        }
        if (before instanceof List<?> a && after instanceof List<?> b) {
            if (a.size()!=b.size()) return false;
            for (int i=0;i<a.size();i++) if (!sameComponent(a.get(i),b.get(i))) return false;
            return true;
        }
        if (before instanceof Map<?,?> a && after instanceof Map<?,?> b) {
            if (!a.keySet().equals(b.keySet())) return false;
            for (var entry : a.entrySet()) if (!sameComponent(entry.getValue(),b.get(entry.getKey()))) return false;
            return true;
        }
        return before.equals(after);
    }

    private static void validate(Type expected,Object value) {
        if (expected instanceof Class<?> cls) {
            if (cls.isPrimitive()) {
                if (value==null || value.getClass()!=BOXED.get(cls))
                    throw new IllegalArgumentException("Journal primitive component differs: "+cls.getName());
            } else if (value!=null && !cls.isInstance(value))
                throw new IllegalArgumentException("Journal component type differs: "+cls.getName());
            return;
        }
        if (value==null) return; // Existing canonical constructors own domain nullability.
        if (expected instanceof ParameterizedType p) {
            validate(p.getRawType(),value);
            if (value instanceof Map<?,?> map)
                map.forEach((k,v) -> { validate(p.getActualTypeArguments()[0],k); validate(p.getActualTypeArguments()[1],v); });
            else if (value instanceof Collection<?> items)
                items.forEach(item -> validate(p.getActualTypeArguments()[0],item));
            else if (value instanceof FillLedger.Fill<?> fill)
                validate(p.getActualTypeArguments()[0],fill.contract());
            else throw new IllegalArgumentException("Unsupported generic journal component: "+expected.getTypeName());
        } else if (expected instanceof GenericArrayType array) {
            if (!value.getClass().isArray()) throw new IllegalArgumentException("Journal array component differs");
            for (int i=0;i<Array.getLength(value);i++) validate(array.getGenericComponentType(),Array.get(value,i));
        } else if (expected instanceof TypeVariable<?> variable) {
            for (Type bound : variable.getBounds()) validate(bound,value);
        } else if (expected instanceof WildcardType wildcard) {
            for (Type bound : wildcard.getUpperBounds()) validate(bound,value);
        } else throw new IllegalArgumentException("Unsupported journal component: "+expected.getTypeName());
    }

    private static Object strictScalar(Node node) {
        Object result=scalar(node);
        String canonical=result instanceof Enum<?> e ? e.name() : result instanceof ZoneId zone ? zone.getId() : result.toString();
        if (!canonical.equals(node.value()) || ZoneId.class.getTypeName().equals(node.type()) && result instanceof ZoneOffset)
            throw new IllegalArgumentException("Noncanonical journal scalar: "+node.type());
        return result;
    }

    private static byte[] binary(String value) {
        byte[] result=Base64.getDecoder().decode(value);
        if (!Base64.getEncoder().encodeToString(result).equals(value))
            throw new IllegalArgumentException("Noncanonical journal binary");
        return result;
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
            Object value=decode(node.children().get(i));
            if (!(value instanceof JsonNode child)) throw new IllegalArgumentException("Invalid JSON object child");
            result.set(key,child);
        }
        return result;
    }

    private static ArrayNode jsonArray(Node node) {
        ArrayNode result = JSON.arrayNode();
        for (Node child : node.children()) {
            Object value=decode(child);
            if (!(value instanceof JsonNode json)) throw new IllegalArgumentException("Invalid JSON array child");
            result.add(json);
        }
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
        if (value instanceof Byte v) return JSON.numberNode(v.intValue());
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
