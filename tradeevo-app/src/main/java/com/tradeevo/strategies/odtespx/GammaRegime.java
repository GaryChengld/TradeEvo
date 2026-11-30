package com.tradeevo.strategies.odtespx;

import java.util.Locale;

/**
 * Normalizes {@code gex_data.gamma_regime}, which is a single word in early files and free text later
 * (for example "Predominantly negative modeled dealer gamma ..."), to {@code positive}, {@code negative} or
 * {@code mixed}.
 */
final class GammaRegime {

    private GammaRegime() {
    }

    /**
     * Null or blank gives null. Text starting with "mixed" or "neutral" gives mixed; otherwise whichever of "positive"
     * and "negative" appears first; neither gives mixed.
     */
    static String normalize(String text) {
        if (text == null || text.isBlank()) {
            return null;
        }
        String s = text.trim().toLowerCase(Locale.ROOT);
        if (s.startsWith("mixed") || s.startsWith("neutral")) {
            return "mixed";
        }
        int pos = s.indexOf("positive");
        int neg = s.indexOf("negative");
        if (pos < 0 && neg < 0) {
            return "mixed";
        }
        if (neg < 0 || (pos >= 0 && pos < neg)) {
            return "positive";
        }
        return "negative";
    }
}
