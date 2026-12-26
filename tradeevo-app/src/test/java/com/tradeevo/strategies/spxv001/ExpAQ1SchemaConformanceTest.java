package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import com.fasterxml.jackson.databind.JavaType;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Journal;
import org.junit.jupiter.api.Test;

/**
 * The schema against the classes the writers serialize: a field, constant or subtype added to or taken from a record
 * without the schema fails here. The row maps of V002HistoricalPopulation have no class; the generated unit of
 * ExpAQ1DocumentTest covers them.
 */
class ExpAQ1SchemaConformanceTest {
    private static final Set<String> ROWS = Set.of("SessionRow", "DecisionRow", "Preparation", "ModelConfiguration",
            "Parameters");
    private static final List<String> PACKAGES = List.of("com.tradeevo.strategies.spxv002.",
            "com.tradeevo.strategies.spxv001.", "com.tradeevo.execution.", "com.tradeevo.market.",
            "com.tradeevo.pricing.");

    private static Class<?> type(String name) {
        for (var prefix : PACKAGES)
            try {
                return Class.forName(prefix + name.replace('.', '$'));
            } catch (ClassNotFoundException e) {
                // The next package.
            }
        throw new AssertionError("No class for the schema type " + name);
    }

    @Test void everyRecordTypeHasExactlyTheSerializedFields() {
        var wrong = new ArrayList<String>();
        ExpAQ1Schema.types().forEach((name, fields) -> {
            if (ROWS.contains(name)) return;
            var mapper = ExpAQ1Compare.JSON_WRITER;
            var described = mapper.getSerializationConfig().introspect(mapper.constructType(type(name)));
            var written = described.findProperties().stream().filter(p -> p.getAccessor() != null)
                    .map(p -> p.getName()).sorted().toList();
            var listed = fields.stream().map(ExpAQ1Schema.Field::name).sorted().toList();
            if (!written.equals(listed)) {
                wrong.add(name + " writes " + written + " and the schema lists " + listed);
                return;
            }
            for (var property : described.findProperties()) {
                if (property.getAccessor() == null) continue;
                var field = fields.stream().filter(f -> f.name().equals(property.getName())).findFirst().orElseThrow();
                var java = property.getAccessor().getType();
                if (!fits(field.spec(), java) || java.isPrimitive() && field.nullable())
                    wrong.add(name + "." + field.name() + " is " + java.toCanonical() + " and the schema says "
                            + field.spec() + (field.nullable() ? "?" : ""));
            }
        });
        assertThat(wrong).isEmpty();
    }

    private static boolean fits(String spec, JavaType java) {
        var c = java.getRawClass();
        if (c == Optional.class) return fits(spec, java.containedType(0));
        // A driver failure is only ever written as null into a usable result.
        if (spec.equals("null")) return !java.isPrimitive();
        if (spec.startsWith("=")) return c == String.class;
        // Jackson writes bytes as base64 text; a fill's contract is a type parameter that the writers fill with a leg.
        if (c == byte[].class) return spec.equals("string");
        if (c == Object.class) return spec.equals("Valuations.Leg");
        if (c == boolean.class || c == Boolean.class) return spec.equals("bool");
        if (c == int.class || c == Integer.class || c == long.class || c == Long.class)
            return spec.equals("int") || spec.equals("nonzero");
        if (c == double.class || c == Double.class) return spec.equals("double");
        if (c == BigDecimal.class) return spec.equals("decimal") || spec.equals("amount");
        if (c == java.time.Duration.class) return spec.equals("duration") || spec.equals("amount");
        if (c == String.class) return spec.equals("string") || spec.equals("text");
        if (c == java.util.UUID.class) return spec.equals("uuid");
        if (c == java.time.Instant.class) return spec.equals("instant");
        if (c == java.time.LocalDate.class) return spec.equals("date");
        if (c == java.time.LocalTime.class) return spec.equals("time");
        if (java.isMapLikeType()) return spec.startsWith("map<")
                ? fits(spec.substring(spec.indexOf(',') + 1, spec.length() - 1), java.getContentType())
                : spec.equals("ModelConfiguration") || spec.equals("Parameters");
        if (java.isCollectionLikeType() || java.isArrayType())
            return (spec.startsWith("list<") || spec.startsWith("set<"))
                    && fits(spec.substring(spec.indexOf('<') + 1, spec.length() - 1), java.getContentType());
        var named = c.getName().substring(c.getName().lastIndexOf('.') + 1).replace('$', '.');
        return spec.equals(named);
    }

    @Test void everyEnumHasExactlyTheConstantsOfItsClass() {
        ExpAQ1Schema.enums().forEach((name, constants) -> assertThat(constants).as(name).containsExactlyInAnyOrder(
                java.util.Arrays.stream(type(name).getEnumConstants()).map(e -> ((Enum<?>) e).name())
                        .toArray(String[]::new)));
    }

    @Test void theRootsAndTheFixedValuesAreTheWritersOwn() {
        assertThat(ExpAQ1Schema.documents())
                .containsExactlyInAnyOrder("session", "decision", "preparation", "binding", "result");
        assertThat(type("HistoricalRun.Binding")).isEqualTo(HistoricalRun.Binding.class);
        assertThat(ExpAQ1Schema.types().get("Parameters")).extracting(ExpAQ1Schema.Field::name)
                .containsExactlyInAnyOrderElementsOf(V002Journal.effectiveParameters().keySet());
        assertThat(ExpAQ1Schema.types().get("Preparation")).extracting(ExpAQ1Schema.Field::name)
                .containsExactlyInAnyOrderElementsOf(Map.of("provenance", 1, "coverageIssues", 2,
                        "pricingEvidence", 3).keySet());
        assertThat(ExpAQ1Schema.types().get("V002Journal.Identity")).filteredOn(f -> f.spec().startsWith("="))
                .extracting(ExpAQ1Schema.Field::spec).containsExactlyInAnyOrder("=V002", "=r5",
                        "=" + com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT);
    }
}
