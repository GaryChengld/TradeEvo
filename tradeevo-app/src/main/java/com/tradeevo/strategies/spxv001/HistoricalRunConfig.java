package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.LocalTime;
import java.util.Objects;

import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.PricingModels;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/** Candidate historical convention. No fees, data vintage, or settlement source are implicit. */
public record HistoricalRunConfig(String revision, Duration barDelay, Duration vixDelay, Duration snapshotLatency,
                                  Duration executionMarkAge, Duration firstMatchDelay, Duration fillReportDelay,
                                  Duration finalityBound, BigDecimal adversePointsPerLeg,
                                  Fees fees, Model model) {
    public HistoricalRunConfig {
        if (revision.isBlank() || adversePointsPerLeg.signum() < 0) {
            throw new IllegalArgumentException("A convention revision and nonnegative adverse adjustment are required");
        }
        for (Duration duration : new Duration[] {
                barDelay, vixDelay, snapshotLatency, executionMarkAge, firstMatchDelay, fillReportDelay, finalityBound}) {
            if (duration.isNegative()) throw new IllegalArgumentException("Durations must be nonnegative");
        }
        if (firstMatchDelay.isZero() || fillReportDelay.isZero() || finalityBound.isZero()
                || fillReportDelay.compareTo(finalityBound) > 0 || finalityBound.compareTo(Duration.ofSeconds(2)) > 0) {
            throw new IllegalArgumentException("Delays must allow causal delivery within the candidate finality bound");
        }
        Objects.requireNonNull(fees);
        Objects.requireNonNull(model);
    }

    public static HistoricalRunConfig candidate(Fees fees, Model model) {
        return new HistoricalRunConfig("v001-r4-historical-candidate-1", Duration.ofSeconds(30), Duration.ofSeconds(30),
                Duration.ZERO, Duration.ofMinutes(5), Duration.ofSeconds(1), Duration.ofSeconds(1),
                Duration.ofSeconds(2), new BigDecimal("0.01"), fees, model);
    }

    public enum FeeKind { CONFIGURED, EXPLICIT_ZERO, UNKNOWN }

    public record Fees(FeeKind kind, BigDecimal dollarsPerContractLeg, String provenance) {
        public Fees {
            Objects.requireNonNull(kind);
            if (provenance.isBlank() || (kind == FeeKind.UNKNOWN) != (dollarsPerContractLeg == null)
                    || (dollarsPerContractLeg != null && (kind == FeeKind.EXPLICIT_ZERO
                    ? dollarsPerContractLeg.signum() != 0 : dollarsPerContractLeg.signum() <= 0))) {
                throw new IllegalArgumentException("Fee amount, category and provenance must agree");
            }
        }

        public BigDecimal forFilledContracts(long contractLegs) {
            return dollarsPerContractLeg == null ? null
                    : dollarsPerContractLeg.multiply(BigDecimal.valueOf(contractLegs));
        }
    }

    public record Model(String provenance, TimeParams clock, BlackScholesParams parameters) {
        public Model {
            if (provenance.isBlank() || !clock.open().equals(LocalTime.of(9, 30))
                    || !clock.expiration().equals(LocalTime.of(16, 0))) {
                throw new IllegalArgumentException("The model must use the verified normal PM session");
            }
            Objects.requireNonNull(parameters);
        }

        /** Reads the exact resolved parameters of the existing TradeEVO pricing configuration. */
        public static Model from(ResolvedPricer resolved, String provenance) {
            if (!PricingModels.BLACK_SCHOLES.equals(resolved.model())) {
                throw new IllegalArgumentException("Candidate leg valuation requires the existing Black-Scholes model");
            }
            var time = resolved.parameters().required("time");
            var p = resolved.parameters().required("params");
            return new Model(provenance, new TimeParams(LocalTime.parse(time.required("open").asText()),
                    LocalTime.parse(time.required("expiration").asText()), time.required("tradingDaysPerYear").asInt(),
                    time.required("sessionMinutes").asInt()), new BlackScholesParams(
                    p.required("ivMultiplier").asDouble(), p.required("vixRef").asDouble(),
                    p.required("multiplierMin").asDouble(), p.required("multiplierMax").asDouble(),
                    p.required("timeSlope").asDouble(), p.required("putSkew").asDouble(),
                    p.required("callSkew").asDouble(), p.required("skew").asDouble(),
                    p.required("rate").asDouble(), p.required("dividend").asDouble()));
        }

        ZeroDteOptionPricer pricer() {
            return new ZeroDteOptionPricer(clock, parameters);
        }
    }
}
