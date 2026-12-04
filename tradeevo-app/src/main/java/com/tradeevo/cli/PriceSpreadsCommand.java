package com.tradeevo.cli;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.Callable;

import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.odtespx.SpreadPriceProbe;
import com.tradeevo.strategies.odtespx.SpreadPriceProbe.Request;
import com.tradeevo.strategies.odtespx.SpreadPriceProbe.Result;

import picocli.CommandLine.Command;
import picocli.CommandLine.Model.CommandSpec;
import picocli.CommandLine.Option;
import picocli.CommandLine.Spec;

/**
 * {@code price-spreads}: read-only model prices of given spreads (M011). Reads only the files of requested dates up
 * to {@code --to}; writes one new JSON file (create-only). Exit codes: 0 done, 2 invalid input.
 */
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
@Command(name = "price-spreads", description = "Price given spreads with the strategy's model (read only).")
public class PriceSpreadsCommand implements Callable<Integer> {

    static final int EXIT_INVALID = 2;

    @Option(names = "--config", required = true, description = "Strategy config JSON file (its settings and dataset).")
    Path config;

    @Option(names = "--data-dir", required = true, description = "Data directory holding {dataset}/{date}.json.")
    Path dataDir;

    @Option(names = "--to", required = true, description = "Last readable date, yyyy-MM-dd; later dates are refused.")
    LocalDate to;

    @Option(names = "--requests", required = true,
            description = "JSON array of {id, date, time, side (CALL|PUT), shortStrike, longStrike}.")
    Path requests;

    @Option(names = "--out", required = true, description = "Result JSON file; must not exist.")
    Path out;

    @Option(names = "--max-gap", defaultValue = "10", description = "Largest gap in minutes to an earlier valid step.")
    int maxGap;

    @Spec
    CommandSpec spec;

    private final SpreadPricers pricers;
    private final ObjectMapper mapper;

    public PriceSpreadsCommand(SpreadPricers pricers, ObjectMapper mapper) {
        this.pricers = pricers;
        this.mapper = mapper;
    }

    @Override
    public Integer call() {
        PrintWriter err = spec.commandLine().getErr();
        try {
            JsonNode strategy = mapper.readTree(config.toFile());
            Path dir = dataDir.resolve(strategy.path("dataset").asText("rawdata"));
            List<Request> list = new ArrayList<>();
            for (JsonNode r : mapper.readTree(requests.toFile())) {
                list.add(new Request(r.path("id").asText(), LocalDate.parse(r.path("date").asText()),
                        LocalTime.parse(r.path("time").asText()), r.path("side").asText(),
                        r.path("shortStrike").asDouble(), r.path("longStrike").asDouble()));
            }
            List<Result> results = SpreadPriceProbe.price(pricers, strategy.path("settings"), date -> {
                Path file = dir.resolve(date + ".json");
                if (!Files.isRegularFile(file)) {
                    return Optional.empty();
                }
                try {
                    return Optional.of(mapper.readTree(file.toFile()));
                } catch (IOException e) {
                    throw new IllegalArgumentException("unreadable " + file + ": " + e.getMessage(), e);
                }
            }, to, maxGap, list);
            ArrayNode array = mapper.createArrayNode();
            for (Result r : results) {
                ObjectNode o = array.addObject();
                o.put("id", r.id());
                o.put("step", r.step() == null ? null : r.step().toString());
                o.put("gapMinutes", r.gapMinutes());
                o.put("gapSeconds", r.gapSeconds());
                o.put("spx", r.spx());
                o.put("vix", r.vix());
                o.put("modelPrice", r.modelPrice());
                o.put("reason", r.reason());
            }
            Files.writeString(out, mapper.writerWithDefaultPrettyPrinter().writeValueAsString(array),
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            return 0;
        } catch (IOException | RuntimeException e) {
            err.println("Error: " + e.getMessage());
            return EXIT_INVALID;
        } finally {
            err.flush();
        }
    }
}
