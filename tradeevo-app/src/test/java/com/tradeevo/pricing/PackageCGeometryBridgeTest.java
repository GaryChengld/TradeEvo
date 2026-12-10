package com.tradeevo.pricing;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.tradeevo.strategies.iracs.PackageCGeometryBridge;

class PackageCGeometryBridgeTest {

    @Test
    void usesExistingPricerForSyntheticPutAndCallGeometry() {
        var put = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, false);
        var call = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "CCS", PricingFixtures.OPTIONS, false);

        assertThat(put.state()).isEqualTo("VALID");
        assertThat(call.state()).isEqualTo("VALID");
        assertThat(put.isd()).isPositive();
        assertThat(call.isd()).isPositive();
        assertThat(put.longStrike()).isEqualByComparingTo(put.shortStrike().subtract(new java.math.BigDecimal("10")));
        assertThat(call.longStrike()).isEqualByComparingTo(call.shortStrike().add(new java.math.BigDecimal("10")));
        assertThat(put.shortPremium().subtract(new java.math.BigDecimal("1.10")).abs())
                .isLessThanOrEqualTo(new java.math.BigDecimal("1.10"));
        assertThat(call.shortPremium().subtract(new java.math.BigDecimal("1.10")).abs())
                .isLessThanOrEqualTo(new java.math.BigDecimal("1.10"));
        assertThat(put.normalizedCredit()).isPositive();
        assertThat(call.normalizedCredit()).isPositive();
    }

    @Test
    void rejectsUnknownSideAndDoesNotInventAValidGeometry() {
        var geometry = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "STRADDLE", PricingFixtures.OPTIONS, false);
        assertThat(geometry.state()).isEqualTo("INVALID");
        assertThat(geometry.reason()).isEqualTo("BAD_REQUEST");
    }

    @Test
    void missingInputsAndEarlyCloseStayNonvalidWithoutCallingPricing() {
        var missing = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, Double.NaN,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, false);
        var early = PackageCGeometryBridge.priceAndSelect(PricingFixtures.SPX, 20,
                LocalTime.of(10, 0), "PCS", PricingFixtures.OPTIONS, true);
        assertThat(missing.state()).isEqualTo("UNKNOWN");
        assertThat(missing.reason()).isEqualTo("NO_VIX");
        assertThat(early.state()).isNull();
        assertThat(early.sessionEligibility()).isEqualTo("INELIGIBLE_EARLY_CLOSE");
    }

    @Test
    void selectorUsesSameSyntheticLegContractAsPythonAndBreaksPremiumTiesFartherOut() {
        var legs = List.of(new PackageCGeometryBridge.Leg(new BigDecimal("4995"), new BigDecimal("1.00")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4990"), new BigDecimal("1.20")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4985"), new BigDecimal("1.20")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4980"), new BigDecimal("0.80")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4975"), new BigDecimal("0.20")));
        var geometry = PackageCGeometryBridge.select(5000, "PCS", legs);
        assertThat(geometry.state()).isEqualTo("VALID");
        assertThat(geometry.shortStrike()).isEqualByComparingTo("4985");
        assertThat(geometry.longStrike()).isEqualByComparingTo("4975");
        assertThat(geometry.isd()).isEqualByComparingTo("15");
        assertThat(geometry.rawNetCredit()).isEqualByComparingTo("1.00");
        assertThat(geometry.normalizedCredit()).isEqualByComparingTo("1.00");
        assertThat(geometry.boundaryNormalization()).isEqualTo("NONE");
    }

    @Test
    void appliesIr003BoundaryNormalizationWithoutPromotingZeroCredit() {
        var almost = List.of(new PackageCGeometryBridge.Leg(new BigDecimal("4990"), new BigDecimal("1.10")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4985"), new BigDecimal("0.90")),
                new PackageCGeometryBridge.Leg(new BigDecimal("4980"), new BigDecimal("1.1000000000005")));
        var normalized = PackageCGeometryBridge.select(5000, "PCS", almost);
        assertThat(normalized.state()).isEqualTo("INVALID");
        assertThat(normalized.boundaryNormalization()).isEqualTo("TO_ZERO");
    }
}
