package com.tradeevo.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.error.BadRequestException;
import com.tradeevo.core.strategy.StrategyConfig;

/**
 * Named configuration profiles: {@code settings.profiles} holds them, {@code settings.defaultProfile} names the
 * default and {@code settings.profile} the selected one. What a profile may contain is the strategy's business.
 */
public final class Profiles {

    private Profiles() {
    }

    /**
     * The config with {@code profile} selected, or unchanged when it is null.
     *
     * @throws BadRequestException if the config does not define that profile
     */
    public static StrategyConfig select(StrategyConfig config, String profile) {
        if (profile == null) {
            return config;
        }
        JsonNode settings = config.settingsOrEmpty();
        if (!settings.path("profiles").has(profile)) {
            throw new BadRequestException(
                    "profile: strategy '" + config.id() + "' does not define a profile '" + profile + "'");
        }
        ((ObjectNode) settings).put("profile", profile);
        return new StrategyConfig(config.id(), config.version(), config.description(), config.strategyClass(),
                config.dataset(), settings, config.rules());
    }
}
