package com.tradeevo.research;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * Create-only research outputs (E008), written like the core store: a temp file in the same directory, synced, then
 * published with a hard link, which is atomic and never replaces an existing file. On any failure the temp file is
 * removed. Temp names start with a dot and contain {@code .tmp-}.
 */
public final class CreateOnlyFiles {

    private CreateOnlyFiles() {
    }

    /** True for a temp file name this class creates. */
    public static boolean isTemp(String fileName) {
        return fileName.startsWith(".") && fileName.contains(".tmp-");
    }

    /**
     * Writes {@code value} as gzip-compressed JSON (UTF-8, compact) to a new file and returns the SHA-256 of the
     * uncompressed JSON bytes (the content digest). The gzip header of {@link GZIPOutputStream} is fixed (no file
     * name, modification time 0), but the deflate bytes depend on the JDK's zlib, so the content digest, not the file
     * digest, identifies the content across platforms. A truncated file fails the gzip CRC-32 and length check.
     */
    public static String writeGzipJson(ObjectMapper mapper, Path file, JsonNode value) throws IOException {
        byte[] json = mapper.writer().without(JsonGenerator.Feature.AUTO_CLOSE_TARGET).writeValueAsBytes(value);
        write(file, out -> {
            GZIPOutputStream gz = new GZIPOutputStream(out);
            gz.write(json);
            gz.finish();
        });
        return sha256(json);
    }

    /** The lowercase hex SHA-256 of {@code bytes}. */
    public static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The SHA-256 of a file's bytes. */
    public static String sha256(Path file) throws IOException {
        return sha256(Files.readAllBytes(file));
    }

    /** Writes {@code value} as pretty-printed JSON (UTF-8, LF, final newline) to a new file. */
    public static void writeJson(ObjectMapper mapper, Path file, JsonNode value) throws IOException {
        write(file, out -> {
            String text = mapper.writerWithDefaultPrettyPrinter().writeValueAsString(value).replace("\r\n", "\n");
            out.write((text + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
        });
    }

    /** Reads a gzip JSON file whole: a truncated or corrupt file fails the gzip check or the JSON parse. */
    public static JsonNode readGzipJson(ObjectMapper mapper, Path file) throws IOException {
        try (InputStream in = new GZIPInputStream(Files.newInputStream(file))) {
            return mapper.readTree(in.readAllBytes());
        }
    }

    @FunctionalInterface
    private interface Body {
        void write(OutputStream out) throws IOException;
    }

    private static void write(Path file, Body body) throws IOException {
        Files.createDirectories(file.toAbsolutePath().getParent());
        if (Files.exists(file)) {
            throw new FileAlreadyExistsException(file.toString());
        }
        Path temp = file.resolveSibling("." + file.getFileName() + ".tmp-" + UUID.randomUUID());
        try {
            try (FileChannel channel = FileChannel.open(temp, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                OutputStream out = Channels.newOutputStream(channel);
                body.write(out);
                out.flush();
                channel.force(true);
            }
            Files.createLink(file, temp);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
