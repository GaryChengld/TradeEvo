package com.tradeevo.cli;

import java.util.Arrays;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.ExitCodeGenerator;
import org.springframework.stereotype.Component;

import picocli.CommandLine;

/**
 * Runs {@link BacktestCommand} when the application is started with {@code backtest ...}, and
 * {@link PriceSpreadsCommand} with {@code price-spreads ...}.
 */
@Component
public class CliRunner implements CommandLineRunner, ExitCodeGenerator {

    public static final String COMMAND = "backtest";
    public static final String PRICE_SPREADS = "price-spreads";

    private final ObjectProvider<BacktestCommand> commands;
    private final ObjectProvider<PriceSpreadsCommand> priceSpreads;
    private int exitCode;

    public CliRunner(ObjectProvider<BacktestCommand> commands, ObjectProvider<PriceSpreadsCommand> priceSpreads) {
        this.commands = commands;
        this.priceSpreads = priceSpreads;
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
        }
    }

    @Override
    public int getExitCode() {
        return exitCode;
    }
}
