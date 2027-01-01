package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Records.*;
import static com.tradeevo.strategies.spxv001.ExpAQ1Register.Comparison.B;

/** The bounded-memory comparison gives what the retaining one gave, and never passes off a partial file. */
class ExpAQ1BoundedComparisonTest {
    @TempDir Path temp;
    private static final ExpAQ1Compare.Identity NONE = new ExpAQ1Compare.Identity(null, null, null);

    @Test void theCanonicalHashIsThatOfTheDocumentText() throws Exception {
        // Surrogate pairs straddle any writer buffer; numbers and escapes must be written as toString writes them.
        var node = ExpAQ1Compare.JSON.createObjectNode();
        node.put("text", "é\"\\\n\u0001" + "\ud83d\ude00".repeat(20_000)).put("lone", "x\ud800y");
        node.put("decimal", new java.math.BigDecimal("1.2300E+5")).put("double", 0.1d).putNull("none");
        node.putArray("list").add(1L).add(true).addObject();
        var expected = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(node.toString().getBytes(StandardCharsets.UTF_8)));
        assertThat(ExpAQ1Compare.sha256(node)).isEqualTo(expected);
    }

    /** Records of two types, interleaved differently on each side, with differences in several of them. */
    private Path side(String name, String suffix, boolean swapped) throws IOException {
        var first = record(1, "A", "{\"text\":\"é 😀 " + suffix + "\",\"same\":1,\"list\":[1,2]}");
        var second = record(swapped ? 3 : 2, "B", "{\"n\":1" + suffix.length() + ",\"same\":\"ü\"}");
        var third = record(swapped ? 2 : 3, "A", "{\"text\":\"same\",\"same\":2,\"list\":[1]}");
        var fourth = record(4, "B", "{\"n\":7,\"same\":\"" + suffix + "\"}");
        return Files.writeString(temp.resolve(name),
                swapped ? journal(first, third, second, fourth) : journal(first, second, third, fourth));
    }

    @Test void streamedDifferencesAreTheListedOnesInTheSameOrder() throws Exception {
        var a = side("a.json", "x", false);
        var b = side("b.json", "yy", true);
        var listed = new ExpAQ1Compare(B, NONE, NONE).explanatory();
        listed.journals(a, b);
        var streamed = new ArrayList<ExpAQ1Compare.Difference>();
        var compare = new ExpAQ1Compare(B, NONE, NONE).explanatory(streamed::add);
        compare.journals(a, b);

        assertThat(listed.differences()).extracting(ExpAQ1Compare.Difference::path)
                .contains("journal.order", "journal:A.input.text", "journal:B.input.n", "journal:B.input.same");
        assertThat(streamed).containsExactlyElementsOf(listed.differences());
        assertThat(compare.differences()).isEmpty();
        assertThat(compare.matches()).isFalse();
    }

    @Test void onlyACompleteFileTakesItsFinalName() throws Exception {
        var file = temp.resolve("unit.jsonl");
        var partial = temp.resolve("unit.jsonl.partial");
        assertThatThrownBy(() -> ExpAQ1.writeComplete(file, writer -> {
            writer.write("{\"first\":1}");
            throw new IOException("stopped");
        })).hasMessage("stopped");
        assertThat(file).doesNotExist();
        assertThat(partial).hasContent("{\"first\":1}");

        Files.delete(partial);
        ExpAQ1.writeComplete(file, writer -> writer.write("whole"));
        assertThat(file).hasContent("whole");
        assertThat(partial).doesNotExist();

        assertThatThrownBy(() -> ExpAQ1.writeComplete(file, writer -> writer.write("other")))
                .isInstanceOf(java.nio.file.FileAlreadyExistsException.class);
        assertThat(file).hasContent("whole");
    }
}
