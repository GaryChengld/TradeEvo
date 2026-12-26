package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Register.Comparison.C;
import static com.tradeevo.strategies.spxv001.ExpAQ1Register.Comparison.D;

/** Reproductions of the false passes of comparison register revision 002. */
class ExpAQ1RegressionTest {
    @TempDir Path temp;
    private static final ExpAQ1Compare.Identity NONE = new ExpAQ1Compare.Identity(null, null, null);

    private static JsonNode json(String text) {
        try {
            return ExpAQ1Compare.JSON.readTree(text);
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    private List<ExpAQ1Compare.Difference> journals(ExpAQ1Register.Comparison kind, String a, String b) throws IOException {
        var x = Files.writeString(temp.resolve("x.json"), a);
        var y = Files.writeString(temp.resolve("y.json"), b);
        var compare = new ExpAQ1Compare(kind, NONE, NONE);
        compare.journals(x, y, "11:10");
        return compare.differences();
    }

    private static String record(long ordinal, String type, String input) {
        return "{\"ordinal\":" + ordinal + ",\"requirement\":\"R5\",\"visibleAt\":null,\"runtimeSequence\":null,"
                + "\"occurred\":null,\"providerSequence\":null,\"evidence\":\"MODELED\",\"inputType\":\"x." + type
                + "\",\"input\":" + input + ",\"structuredMaps\":[],\"schemaVersion\":2,"
                + "\"typedEvidence\":" + ExpAQ1Records.typed(json(input)) + "}";
    }

    @Test void c01AnIdentifierOutsideItsFieldIsNotRewritten() {
        var a = new ExpAQ1Compare.Identity("11111111-aaaa", "22222222-bbbb", "a".repeat(40));
        var b = new ExpAQ1Compare.Identity("33333333-cccc", "44444444-dddd", "b".repeat(40));
        var compare = new ExpAQ1Compare(C, a, b);
        compare.record("x", "session", json("{\"note\":\"11111111-aaaa\"}"), json("{\"note\":\"33333333-cccc\"}"));
        assertThat(compare.differences()).hasSize(1);
    }

    @Test void c02MissingIsNotExplicitNull() {
        var compare = new ExpAQ1Compare(D, NONE, NONE);
        compare.record("x", "session", json("{\"a\":null}"), json("{}"));
        assertThat(compare.differences()).hasSize(1);
    }

    @Test void c05ARunWithoutTheExperimentRecordFails() throws IOException {
        var only = "[" + record(1, "A", "1") + "]";
        assertThat(journals(C, only, only)).extracting(ExpAQ1Compare.Difference::path)
                .contains("journal:V002Session$ExperimentIdentity.metadata");
    }

    @Test void c06aAnElementThatIsNotARecordIsNotSkipped() {
        var broken = "[" + record(1, "A", "1") + ",5," + record(2, "A", "2") + "]";
        var other = "[" + record(1, "A", "1") + "]";
        assertThatThrownBy(() -> journals(D, other, broken)).isInstanceOf(IOException.class);
    }

    @Test void c06bDuplicateSetMembersAreRejected() {
        var both = "{\"entry\":{\"sides\":[{\"contractTrace\":{\"listing\":{\"selected\":{\"strikes\":[5,5]}}}}]}}";
        var compare = new ExpAQ1Compare(D, NONE, NONE);
        compare.record("x", "decision", json(both), json(both));
        assertThat(compare.differences()).isNotEmpty();
    }

    @Test void c06cRepeatedMapKeysAreRejected() throws IOException {
        var repeated = "[" + record(1, "A", "1").replace("\"structuredMaps\":[]",
                "\"structuredMaps\":[{\"path\":\"input.m\",\"entries\":[{\"key\":\"a\",\"value\":1},"
                        + "{\"key\":\"a\",\"value\":1}]}]") + "]";
        assertThat(journals(D, repeated, repeated)).isNotEmpty();
    }

    @Test void c06dUnalignedOrdinalsDoNotMatchByValue() throws IOException {
        var both = "[" + record(1, "V002Session$LifecycleIdentity", "{\"journalOrdinal\":99}") + "]";
        assertThat(journals(D, both, both)).isNotEmpty();
    }

    @Test void c06fAMismatchNamesTheField() throws IOException {
        var a = "[" + record(1, "A", "{\"deep\":{\"v\":1}}") + "]";
        var b = "[" + record(1, "A", "{\"deep\":{\"v\":2}}") + "]";
        assertThat(journals(D, a, b)).extracting(ExpAQ1Compare.Difference::path).containsExactly("journal:A.input.deep.v");
    }

    @Test void c07ACountThatIsNotACountFails() {
        var compare = new ExpAQ1Compare(C, NONE, NONE);
        compare.record("x", "session", json("{\"result\":{\"journalRecords\":-1}}"),
                json("{\"result\":{\"journalRecords\":2}}"));
        assertThat(compare.differences()).isNotEmpty();
    }

    @Test void c08AValuationIsNotOmittedForItsTimeAlone() throws IOException {
        var valuation = "[" + record(1, "V002Session$ValuationAssessment",
                "{\"decision\":{\"nominal\":\"11:10\"}}") + "]";
        assertThat(journals(C, valuation, "[]")).extracting(ExpAQ1Compare.Difference::path)
                .contains("journal:V002Session$ValuationAssessment.count");
    }

    @Test void c03AStageWithAnUnlistedFileIsNotAccepted() throws IOException {
        var units = ExpAQ1Plan.units(ExpAQ1Plan.Stage.G5);
        var dir = Files.createDirectory(temp.resolve("g5"));
        Files.writeString(dir.resolve("comparisons.jsonl"), "{}\n");
        var body = ExpAQ1Compare.JSON.createObjectNode().put("experiment", ExpAQ1Plan.EXPERIMENT).put("stage", "G5")
                .put("status", "PASS").put("protocolCommit", ExpAQ1Plan.PROTOCOL_COMMIT)
                .put("sourceCommit", "a".repeat(40)).put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        units.forEach(u -> body.withArray("units").add(u.identity()));
        body.putObject("files").put("comparisons.jsonl", ExpAReplay.sha256(dir.resolve("comparisons.jsonl")));
        Files.writeString(dir.resolve("receipt.json"), body.toString());
        var binding = new ExpAQ1.Binding("a".repeat(40), "e".repeat(64));
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, ExpAQ1Plan.Stage.G5, binding, units))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test void c04ARecordWithoutTheSupplementIdentityDoesNotAuthorize() throws IOException {
        var body = ExpAQ1Compare.JSON.createObjectNode().put("experiment", ExpAQ1Plan.EXPERIMENT)
                .put("authorization", ExpAQ1Plan.EXECUTION_AUTHORIZATION)
                .put("protocolCommit", ExpAQ1Plan.PROTOCOL_COMMIT).put("sourceCommit", "a".repeat(40))
                .put("inputQualityPolicy", "VIX-Q1")
                .put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256()).put("aq1R03", "CLOSED")
                .put("coordinatorEngineeringAcceptance", "synthetic");
        var file = Files.writeString(temp.resolve("authorization.json"), body.toString());
        assertThatThrownBy(() -> ExpAQ1.authorize(file, "a".repeat(40))).isInstanceOf(IllegalArgumentException.class);
    }
}
