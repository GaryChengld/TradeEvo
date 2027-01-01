package com.tradeevo.research;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import com.fasterxml.jackson.databind.ObjectMapper;

class ResearchDataWriterTest {

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();

    @TempDir
    Path dir;

    private List<Path> files() throws IOException {
        try (Stream<Path> s = Files.list(dir)) {
            return s.toList();
        }
    }

    @Test
    void writesIncrementallyThroughABoundedBuffer() throws IOException {
        try (ResearchDataWriter writer = new ResearchDataWriter(dir)) {
            String line = "x".repeat(1000);
            for (int i = 0; i < 200; i++) {
                writer.write(line);
            }
            // Before completion, all but at most one buffer is already in the file.
            assertThat(Files.size(writer.partFile())).isGreaterThanOrEqualTo(200_000L - ResearchDataWriter.BUFFER_CHARS);
        }
    }

    @Test
    void completeRenamesAndCloseAloneLeavesThePartName() throws IOException {
        Path part;
        try (ResearchDataWriter writer = new ResearchDataWriter(dir)) {
            writer.write("{}");
            part = writer.partFile();
        }
        assertThat(files()).containsExactly(part);
        assertThat(part.toString()).endsWith(".events.jsonl.part");

        try (ResearchDataWriter writer = new ResearchDataWriter(dir)) {
            writer.write("{}");
            Path done = writer.complete("run-1");
            assertThat(done).isEqualTo(dir.resolve("run-1.events.jsonl")).hasContent("{}");
            assertThat(writer.partFile()).doesNotExist();
            assertThatThrownBy(() -> writer.write("late")).isInstanceOf(IOException.class);
        }
    }

    @Test
    void neverReplacesAnExistingFile() throws IOException {
        Files.writeString(dir.resolve("run-1.events.jsonl"), "old");
        try (ResearchDataWriter writer = new ResearchDataWriter(dir)) {
            writer.write("new");
            assertThatThrownBy(() -> writer.complete("run-1")).isInstanceOf(FileAlreadyExistsException.class);
        }
        assertThat(dir.resolve("run-1.events.jsonl")).hasContent("old");
    }

    @Test
    void aMissingDirectoryIsAnErrorAndIsNotReplaced() {
        assertThatThrownBy(() -> new ResearchDataWriter(dir.resolve("absent"))).isInstanceOf(NoSuchFileException.class);
        assertThat(dir.resolve("absent")).doesNotExist();
    }

    @Test
    void collectorWritesOneNumberedLinePerEvent() throws IOException {
        try (ResearchDataWriter writer = new ResearchDataWriter(dir)) {
            ResearchDataCollector collector = new ResearchDataCollector(mapper, writer);
            collector.observe("a", () -> Map.of("v", 1));
            collector.observe("b", () -> "two");
            assertThat(collector.failure()).isNull();
            assertThat(writer.complete("r")).content().isEqualTo("""
                    {"seq":1,"type":"a","data":{"v":1}}
                    {"seq":2,"type":"b","data":"two"}
                    """);
        }
    }

    @Test
    void theFirstFailureIsKeptAndRepeated() throws IOException {
        ResearchDataWriter writer = new ResearchDataWriter(dir);
        writer.close();
        ResearchDataCollector collector = new ResearchDataCollector(mapper, writer);
        String big = "x".repeat(ResearchDataWriter.BUFFER_CHARS * 2);
        assertThatThrownBy(() -> collector.observe("a", () -> big)).isInstanceOf(UncheckedIOException.class);
        RuntimeException first = collector.failure();
        assertThat(first).isNotNull();
        assertThatThrownBy(() -> collector.observe("b", () -> 1)).isSameAs(first);
    }
}
