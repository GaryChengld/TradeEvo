package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class GammaRegimeTest {

    @Test
    void normalizesFreeText() {
        assertThat(GammaRegime.normalize("positive")).isEqualTo("positive");
        assertThat(GammaRegime.normalize(" Negative ")).isEqualTo("negative");
        assertThat(GammaRegime.normalize("Predominantly negative modeled dealer gamma.")).isEqualTo("negative");
        assertThat(GammaRegime.normalize("mixed/model-dependent; positive in current chain heatmap")).isEqualTo("mixed");
        assertThat(GammaRegime.normalize("neutral/uncertain")).isEqualTo("mixed");
        assertThat(GammaRegime.normalize("positive gamma near premarket spot; estimates remain mixed")).isEqualTo("positive");
        assertThat(GammaRegime.normalize("unclear")).isEqualTo("mixed");
        assertThat(GammaRegime.normalize(null)).isNull();
        assertThat(GammaRegime.normalize("  ")).isNull();
    }
}
