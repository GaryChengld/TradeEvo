package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * The register digest is an identity that separate processes compare (authorization record, preflight, stage
 * receipts, G8 gate), so it is pinned and computed in more than one JVM: an unordered collection can give the pinned
 * bytes in one process and other bytes in the next.
 */
class ExpAQ1RegisterDeterminismTest {
    /** Register revision 007. A change here is a change of the register and needs its own disposition. */
    private static final String REGISTER_007 = "0ea46e8b362df25fa76b9bf77eec24576469c59bc780b396f9474a7ee926b09a";
    private static final int PROCESSES = 8;

    @TempDir Path temp;

    @Test void theDigestIsThePinnedRegister007() {
        assertThat(ExpAQ1Compare.registerSha256()).isEqualTo(REGISTER_007);
    }

    @Test void theClockFieldsAreSerializedInOneOrder() throws IOException {
        var fields = ExpAQ1Compare.JSON.readTree(ExpAQ1Register.digestedBytes()).at("/clockReconciliation/fields");
        assertThat(fields).hasSize(3).allSatisfy(field -> {
            var names = new ArrayList<String>();
            field.fieldNames().forEachRemaining(names::add);
            assertThat(names).containsExactly("id", "rule", "paths");
        });
    }

    @Test void everyProcessWritesThePinnedRegister() throws Exception {
        var java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        for (int i = 0; i < PROCESSES; i++) {
            var file = temp.resolve("register-" + i + ".json");
            var log = temp.resolve("register-" + i + ".log");
            var process = new ProcessBuilder(java, "-Xmx128m", "-XX:+UseSerialGC", "-cp",
                    System.getProperty("java.class.path"), ExpAQ1.class.getName(), "REGISTER", file.toString())
                    .redirectErrorStream(true).redirectOutput(log.toFile()).start();
            try {
                assertThat(process.waitFor(2, TimeUnit.MINUTES)).as("process %d finished", i).isTrue();
            } finally {
                process.destroyForcibly();
            }
            assertThat(process.exitValue()).as(Files.readString(log)).isZero();
            assertThat(sha256(Files.readAllBytes(file))).as("process %d", i).isEqualTo(REGISTER_007);
        }
    }

    private static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
