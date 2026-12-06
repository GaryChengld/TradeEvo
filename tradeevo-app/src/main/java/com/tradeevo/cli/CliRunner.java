package com.tradeevo.cli;

import java.util.Arrays;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.ExitCodeGenerator;
import org.springframework.stereotype.Component;

import picocli.CommandLine;

/**
 * Runs {@link BacktestCommand} when the application is started with {@code backtest ...}, and
 * {@link PriceSpreadsCommand} with {@code price-spreads ...}, and {@link E008BatchCommand} with {@code e008-batch ...}.
 */
@Component
public class CliRunner implements CommandLineRunner, ExitCodeGenerator {

    public static final String COMMAND = "backtest";
    public static final String PRICE_SPREADS = "price-spreads";
    public static final String E008_BATCH = "e008-batch";

    private final ObjectProvider<BacktestCommand> commands;
    private final ObjectProvider<PriceSpreadsCommand> priceSpreads;
    private final ObjectProvider<E008BatchCommand> e008Batch;
    private int exitCode;

    public CliRunner(ObjectProvider<BacktestCommand> commands, ObjectProvider<PriceSpreadsCommand> priceSpreads,
            ObjectProvider<E008BatchCommand> e008Batch) {
        this.commands = commands;
        this.priceSpreads = priceSpreads;
        this.e008Batch = e008Batch;
    }

    @Override
    public void run(String... args) {
        if (args.length == 0) {
            return;
        }
        String[] rest = Arrays.copyOfRange(args, 1, args.length);
        if (COMMAND.equals(args[0])) {
            exitCode = new CommandLine(commands.getObject()).execute(rest);
        } else if (PRICE_SPREADS.equals(args[0])) {
            exitCode = new CommandLine(priceSpreads.getObject()).execute(rest);
        } else if (E008_BATCH.equals(args[0])) {
            exitCode = new CommandLine(e008Batch.getObject()).execute(rest);
        }
    }

    @Override
    public int getExitCode() {
        return exitCode;
    }
}
