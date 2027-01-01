package com.tradeevo.research;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

/**
 * Writes one run's research data as JSON lines into a directory the caller chose. Lines go to the file through a
 * fixed-size buffer; nothing is retained. The file is named {@code *.events.jsonl.part} until {@link #complete}
 * renames it, so a file without that suffix is always complete. Existing files are never replaced.
 */
public final class ResearchDataWriter implements AutoCloseable {

    static final String SUFFIX = ".events.jsonl";
    static final int BUFFER_CHARS = 64 * 1024;

    private final Path directory;
    private final Path part;
    private final BufferedWriter out;

    /** @param directory an existing directory; there is no default and no fallback */
    public ResearchDataWriter(Path directory) throws IOException {
        this.directory = directory;
        this.part = directory.resolve("research-" + UUID.randomUUID() + SUFFIX + ".part");
        this.out = new BufferedWriter(new OutputStreamWriter(
                Files.newOutputStream(part, StandardOpenOption.CREATE_NEW), StandardCharsets.UTF_8), BUFFER_CHARS);
    }

    /** The unfinished file. */
    public Path partFile() {
        return part;
    }

    /** Appends one line; {@code json} must not contain a line break. */
    public void write(String json) throws IOException {
        out.write(json);
        out.write('\n');
    }

    /** Closes the file and gives it its final name, {@code <runId>.events.jsonl}. */
    public Path complete(String runId) throws IOException {
        out.close();
        Path target = directory.resolve(runId + SUFFIX);
        if (Files.exists(target)) {
            throw new FileAlreadyExistsException(target.toString());
        }
        return Files.move(part, target);
    }

    /** Releases the file. Without {@link #complete} it keeps the {@code .part} name. */
    @Override
    public void close() throws IOException {
        out.close();
    }
}
