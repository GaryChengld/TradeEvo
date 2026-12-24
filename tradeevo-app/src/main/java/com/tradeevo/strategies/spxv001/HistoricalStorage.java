package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.LongSupplier;

import com.fasterxml.jackson.databind.ObjectMapper;

/** Physical storage safety of a large historical run on NTFS: compression, budget, reserve and monitoring. */
final class HistoricalStorage {
    static final long RESERVE_BYTES = 20_000_000_000L;
    /** Largest retained journals of 148 sessions were below 4.6 GB logical; one unit may be written before a check. */
    static final long UNIT_HEADROOM_BYTES = 5_000_000_000L;
    /** Four variants at the largest retained per-variant allocation (28 GB), plus evidence packaging. */
    static final long ESTIMATED_PEAK_BYTES = 114_000_000_000L;
    private static final int PROJECT_AFTER_UNITS = 8;
    private static final int COMPRESSED_ATTRIBUTE = 0x800;
    private static final ObjectMapper JSON = new ObjectMapper();

    static final class StorageStop extends RuntimeException {
        StorageStop(String message) { super(message); }
    }

    private HistoricalStorage() {}

    /** Create-only, then compressed before anything is written into it. */
    static void newCompressedDirectory(Path output) throws IOException {
        Files.createDirectory(output);
        var process = new ProcessBuilder("compact.exe", "/c", "/q", output.toAbsolutePath().toString())
                .redirectErrorStream(true).redirectOutput(ProcessBuilder.Redirect.DISCARD).start();
        try {
            if (process.waitFor() != 0) throw new IllegalStateException("NTFS compression could not be enabled: " + output);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while enabling NTFS compression", e);
        }
        requireCompressed(output);
    }

    static boolean compressed(Path path) throws IOException {
        return ((Integer) Files.getAttribute(path, "dos:attributes") & COMPRESSED_ATTRIBUTE) != 0;
    }

    /** The directory, and a new child file and directory, must carry the compression attribute. */
    static void requireCompressed(Path output) throws IOException {
        var probeDirectory = Files.createTempDirectory(output, "compression-probe");
        var probe = Files.write(probeDirectory.resolve("probe"), new byte[1 << 20]);
        try {
            if (!compressed(output) || !compressed(probeDirectory) || !compressed(probe)
                    || allocatedBytes(probe) >= Files.size(probe))
                throw new IllegalStateException("NTFS compression is not effective in " + output);
        } finally {
            Files.delete(probe);
            Files.delete(probeDirectory);
        }
    }

    static void requireBudget(long freeBytes) {
        requireBudget(freeBytes, ESTIMATED_PEAK_BYTES);
    }

    static void requireBudget(long freeBytes, long estimatedPeakBytes) {
        if (freeBytes < estimatedPeakBytes + RESERVE_BYTES)
            throw new IllegalStateException("Physical storage budget is insufficient: free " + freeBytes + ", estimated peak "
                    + estimatedPeakBytes + " plus reserve " + RESERVE_BYTES);
    }

    static Map<String, Object> budget(long freeBytes) {
        return Map.of("freeBytesAtStart", freeBytes, "estimatedPeakBytes", ESTIMATED_PEAK_BYTES, "reserveBytes", RESERVE_BYTES,
                "unitHeadroomBytes", UNIT_HEADROOM_BYTES, "outputCompression", "NTFS, verified on directory and children");
    }

    private static final MethodHandle COMPRESSED_SIZE = Linker.nativeLinker().downcallHandle(
            SymbolLookup.libraryLookup("kernel32", Arena.global()).find("GetCompressedFileSizeW").orElseThrow(),
            FunctionDescriptor.of(ValueLayout.JAVA_INT, ValueLayout.ADDRESS, ValueLayout.ADDRESS));

    /** Bytes actually allocated on disk for one file. */
    static long allocatedBytes(Path file) throws IOException {
        try (var arena = Arena.ofConfined()) {
            var name = arena.allocateFrom(file.toAbsolutePath().toString(), StandardCharsets.UTF_16LE);
            var high = arena.allocate(ValueLayout.JAVA_INT);
            int low = (int) COMPRESSED_SIZE.invokeExact(name, high);
            if (low == -1 && !Files.exists(file)) throw new IOException("Cannot measure " + file);
            return Integer.toUnsignedLong(high.get(ValueLayout.JAVA_INT, 0)) << 32 | Integer.toUnsignedLong(low);
        } catch (IOException | RuntimeException e) {
            throw e;
        } catch (Throwable e) {
            throw new IOException("Cannot measure " + file, e);
        }
    }

    /** Checked between session-variant units, so a stop leaves whole units behind. */
    static final class Guard {
        private final Path log;
        private final int totalUnits;
        private final LongSupplier free;
        private int completed;
        private long logical, allocated;

        Guard(Path output, int totalUnits, LongSupplier free) {
            this.log = output.resolve("storage-monitoring.jsonl");
            this.totalUnits = totalUnits;
            this.free = free;
        }

        int completedUnits() { return completed; }

        void beforeUnit() {
            long available = free.getAsLong();
            if (available - UNIT_HEADROOM_BYTES < RESERVE_BYTES)
                throw new StorageStop("Physical free space " + available + " no longer covers the safety reserve");
        }

        void afterUnit(Path unitDirectory, Map<String, ?> identity) throws IOException {
            try (var files = Files.walk(unitDirectory)) {
                for (var file : files.filter(Files::isRegularFile).toList()) {
                    logical += Files.size(file);
                    allocated += allocatedBytes(file);
                }
            }
            completed++;
            long available = free.getAsLong();
            long projected = Math.round((double) allocated / completed * (totalUnits - completed));
            var line = new LinkedHashMap<String, Object>();
            line.put("timestamp", Instant.now().toString());
            line.putAll(identity);
            line.put("completedUnits", completed);
            line.put("totalUnits", totalUnits);
            line.put("logicalBytes", logical);
            line.put("allocatedBytes", allocated);
            line.put("freeBytes", available);
            line.put("compressionRatio", allocated == 0 ? null : (double) logical / allocated);
            line.put("projectedRemainingBytes", projected);
            Files.writeString(log, JSON.writeValueAsString(line) + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
            if (completed >= PROJECT_AFTER_UNITS && available - projected < RESERVE_BYTES)
                throw new StorageStop("Projected remaining output " + projected + " would breach the safety reserve; free "
                        + available);
        }
    }
}
