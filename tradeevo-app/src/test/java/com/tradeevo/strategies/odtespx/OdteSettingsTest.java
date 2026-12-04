package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

class OdteSettingsTest {

    private static List<String> errorsWith(String key, String value) {
        ObjectNode settings = (ObjectNode) json("{'points':{}}");
        settings.set(key, json(value));
        return OdteSettings.errors(settings);
    }

    @Test
    void defaultsApplyWhenOmitted() {
        OdteSettings s = OdteSettings.parse(json("{'points':{}}"));
        assertThat(s.entryStart()).isEqualTo(LocalTime.of(10, 0));
        assertThat(s.entryEnd()).isEqualTo(LocalTime.of(15, 0));
        assertThat(s.exitBy()).isEqualTo(LocalTime.of(15, 45));
        assertThat(s.stepMinutes()).isEqualTo(5);
        assertThat(s.maxEntriesPerDay()).isEqualTo(1);
        assertThat(s.scoreThreshold()).isEqualTo(5);
        assertThat(s.shortDelta()).isEqualTo(0.10);
        assertThat(s.width()).isEqualTo(10);
        assertThat(s.strikeStep()).isEqualTo(5);
        assertThat(s.minCredit()).isEqualTo(0.75);
        assertThat(s.enforceMinCredit()).isFalse();
        assertThat(s.takeProfitFraction()).isEqualTo(0.25);
        assertThat(s.stopLossMultiple()).isEqualTo(2.0);
        assertThat(s.slippage()).isEqualTo(0.05);
        assertThat(s.commission()).isEqualTo(0);
        assertThat(s.maxSpxAgeMinutes()).isEqualTo(10);
        assertThat(s.vixLimits()).isEqualTo(new VixValidation.Limits(5, 100, 0.5));
        assertThat(s.trace()).isFalse();
        assertThat(s.asOf()).isNull();
        assertThat(OdteSettings.errors(json("{'points':{}}"))).isEmpty();
    }

    @Test
    void rejectsUnknownKey() {
        assertThat(errorsWith("foo", "1")).contains("settings.foo: unknown setting");
        assertThat(errorsWith("stepMinutes", "1440")).contains("settings.stepMinutes: must be > 0 and <= 390");
        assertThat(errorsWith("stepMinutes", "390")).noneMatch(e -> e.startsWith("settings.stepMinutes"));
    }

    @Test
    void pointsAreRequiredIntegers() {
        assertThat(OdteSettings.errors(json("{}"))).contains("settings.points: required");
        assertThat(OdteSettings.errors(json("{'points':{'x':'two'}}"))).contains("settings.points.x: must be an integer");
    }

    @Test
    void timesMustBeOrdered() {
        ObjectNode s = (ObjectNode) json("{'points':{},'entryStart':'15:00','entryEnd':'10:00'}");
        assertThat(OdteSettings.errors(s)).contains("settings.entryEnd: must be after entryStart");
        assertThat(errorsWith("exitBy", "'14:00'")).contains("settings.exitBy: must be after entryEnd");
        assertThat(errorsWith("exitBy", "'16:05'")).contains("settings.exitBy: must be at or before 16:00");
        assertThat(errorsWith("entryStart", "'10am'")).contains("settings.entryStart: must be HH:mm");
        assertThat(errorsWith("asOf", "'11:3'")).contains("settings.asOf: must be HH:mm");
    }

    @Test
    void widthMustBeAMultipleOfStrikeStep() {
        assertThat(errorsWith("width", "7")).contains("settings.width: must be a multiple of strikeStep (5)");
    }

    @Test
    void rangesAreChecked() {
        assertThat(errorsWith("shortDelta", "0")).contains("settings.shortDelta: must be > 0 and < 0.5");
        assertThat(errorsWith("shortDelta", "0.5")).contains("settings.shortDelta: must be > 0 and < 0.5");
        assertThat(errorsWith("takeProfitFraction", "1")).contains("settings.takeProfitFraction: must be > 0 and < 1");
        assertThat(errorsWith("stopLossMultiple", "1")).contains("settings.stopLossMultiple: must be > 1");
        assertThat(errorsWith("slippage", "-0.01")).contains("settings.slippage: must be >= 0");
        assertThat(errorsWith("commission", "-1")).contains("settings.commission: must be >= 0");
        assertThat(errorsWith("minCredit", "-1")).contains("settings.minCredit: must be >= 0");
        assertThat(errorsWith("stepMinutes", "0")).contains("settings.stepMinutes: must be > 0 and <= 390");
        assertThat(errorsWith("stepMinutes", "2.5")).contains("settings.stepMinutes: must be an integer");
        assertThat(errorsWith("maxEntriesPerDay", "0")).contains("settings.maxEntriesPerDay: must be >= 1");
        assertThat(errorsWith("scoreThreshold", "0")).contains("settings.scoreThreshold: must be > 0");
        assertThat(errorsWith("maxAddAgeMinutes", "0")).contains("settings.maxAddAgeMinutes: must be > 0");
        assertThat(errorsWith("width", "0")).contains("settings.width: must be > 0");
        assertThat(errorsWith("enforceMinCredit", "'yes'")).contains("settings.enforceMinCredit: must be a boolean");
        assertThat(errorsWith("shortDelta", "'x'")).contains("settings.shortDelta: must be a number");
        assertThat(errorsWith("vixMin", "0")).contains("settings.vixMin: must be > 0");
        assertThat(errorsWith("vixMax", "5")).contains("settings.vixMax: must be > vixMin (5)");
        assertThat(errorsWith("maxVixStepChange", "0")).contains("settings.maxVixStepChange: must be > 0");
        assertThat(errorsWith("maxVixStepChange", "'x'")).contains("settings.maxVixStepChange: must be a number");
    }

    // --- strategy-level validation -------------------------------------------------------------

    private static final OdteSpxCreditSpreadStrategy STRATEGY =
            new OdteSpxCreditSpreadStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));

    private static StrategyConfig config(JsonNode settings, List<RuleConfig> rules) {
        return new StrategyConfig("odte", null, null, OdteSpxCreditSpreadStrategy.class.getName(), null, settings, rules);
    }

    private static RuleConfig rule(String name, String action) {
        return new RuleConfig(name, "Compare", json("{'field':'vix','operator':'>','value':0}"), action);
    }

    @Test
    void ruleActionsAndPointsMustAgree() {
        List<String> errors = STRATEGY.validate(config(json("{'points':{'a':1,'extra':2}}"),
                List.of(rule("a", "SCORE_CALL"), rule("b", "SCORE_PUT"), rule("c", "OPEN"))));
        assertThat(errors).contains(
                "rules[2].action: must be one of GATE, SCORE_CALL, SCORE_PUT, SCORE_BOTH, CLOSE",
                "settings.points.b: required for rule b",
                "settings.points.extra: no SCORE rule with this name");
    }

    @Test
    void aValidConfigHasNoErrors() {
        assertThat(STRATEGY.validate(config(json("{'points':{'a':1}}"),
                List.of(rule("a", "SCORE_BOTH"), rule("g", "GATE"))))).isEmpty();
    }

    @Test
    void pricingModelMustBeBlackScholes() {
        assertThat(STRATEGY.validate(config(json("{'points':{},'pricing':{'model':'empirical'}}"), List.of())))
                .contains("settings.pricing.model: must be black-scholes (strike selection needs option deltas)");
        assertThat(STRATEGY.validate(config(json("{'points':{},'pricing':{'model':'nope'}}"), List.of())))
                .anyMatch(e -> e.startsWith("settings.pricing"));
    }

    @Test
    void confirmationSettingsDefault() {
        OdteSettings s = OdteSettings.parse(json("{'points':{}}"));
        assertThat(s.entryConfirmationSteps()).isEqualTo(1);
        assertThat(s.entryConfirmationPreWindow()).isFalse();
    }

    @Test
    void confirmationSettingsParse() {
        ObjectNode s = (ObjectNode) json("{'points':{},'entryConfirmationSteps':2,'entryConfirmationPreWindow':true}");
        assertThat(OdteSettings.errors(s)).isEmpty();
        OdteSettings parsed = OdteSettings.parse(s);
        assertThat(parsed.entryConfirmationSteps()).isEqualTo(2);
        assertThat(parsed.entryConfirmationPreWindow()).isTrue();
        assertThat(OdteSettings.errors(json("{'points':{},'entryConfirmationSteps':1}"))).isEmpty();
        assertThat(OdteSettings.errors(json("{'points':{},'entryConfirmationSteps':3,'entryConfirmationPreWindow':false}")))
                .isEmpty();
    }

    @Test
    void confirmationSettingsRejectBadValues() {
        for (String bad : List.of("0", "-1", "1.5", "'2'", "true", "[2]")) {
            assertThat(errorsWith("entryConfirmationSteps", bad)).as(bad).isNotEmpty()
                    .allMatch(e -> e.startsWith("settings.entryConfirmationSteps:"));
        }
        for (String bad : List.of("1", "'true'", "0")) {
            assertThat(errorsWith("entryConfirmationPreWindow", bad)).as(bad).isNotEmpty()
                    .allMatch(e -> e.startsWith("settings.entryConfirmationPreWindow:"));
        }
        assertThat(errorsWith("entryConfirmationPreWindow", "true")).isNotEmpty()
                .allMatch(e -> e.startsWith("settings.entryConfirmationPreWindow:"));
        assertThat(OdteSettings.errors(json("{'points':{},'entryConfirmationSteps':1,'entryConfirmationPreWindow':true}")))
                .isNotEmpty().allMatch(e -> e.startsWith("settings.entryConfirmationPreWindow:"));
    }

    @Test
    void priceScenarioIsOptional() {
        assertThat(OdteSettings.parse(json("{'points':{}}")).priceScenario()).isNull();
    }

    @Test
    void priceScenarioParses() {
        ObjectNode s = (ObjectNode) json("{'points':{}}");
        s.set("priceScenario", json("{'entryMultiplier':0.6,'markMultiplier':1.2}"));
        assertThat(OdteSettings.errors(s)).isEmpty();
        assertThat(OdteSettings.parse(s).priceScenario()).isEqualTo(new PriceScenario(0.6, 1.2));
    }

    @Test
    void priceScenarioRejectsBadValues() {
        for (String bad : List.of("{'entryMultiplier':0,'markMultiplier':1}",
                "{'entryMultiplier':-1,'markMultiplier':1}", "{'entryMultiplier':'x','markMultiplier':1}",
                "{'markMultiplier':1}", "{'entryMultiplier':1}",
                "{'entryMultiplier':1,'markMultiplier':1,'foo':2}", "5")) {
            assertThat(errorsWith("priceScenario", bad)).as(bad).isNotEmpty()
                    .allMatch(e -> e.startsWith("settings.priceScenario"));
        }
        assertThat(errorsWith("priceScenario", "{'entryMultiplier':0,'markMultiplier':1}"))
                .containsExactly("settings.priceScenario.entryMultiplier: must be a finite number > 0");
        assertThat(errorsWith("priceScenario", "{'entryMultiplier':1,'markMultiplier':1,'foo':2}"))
                .containsExactly("settings.priceScenario.foo: unknown setting");
        assertThat(errorsWith("priceScenario", "5")).containsExactly("settings.priceScenario: must be an object");
    }

    @Test
    void stopTriggerDefaultsToMark() {
        assertThat(OdteSettings.parse(json("{'points':{}}")).stopTrigger()).isEqualTo(StopTrigger.MARK);
        assertThat(OdteSettings.parse(json("{'points':{},'stopTrigger':'STRIKE_TOUCH'}")).stopTrigger())
                .isEqualTo(StopTrigger.STRIKE_TOUCH);
        assertThat(errorsWith("stopTrigger", "'MARK'")).isEmpty();
        assertThat(errorsWith("stopTrigger", "'STRIKE_TOUCH'")).isEmpty();
    }

    @Test
    void unknownStopTriggerRejected() {
        assertThat(errorsWith("stopTrigger", "'BAR_TOUCH'"))
                .containsExactly("settings.stopTrigger: must be MARK or STRIKE_TOUCH");
        assertThat(errorsWith("stopTrigger", "'strike_touch'"))
                .containsExactly("settings.stopTrigger: must be MARK or STRIKE_TOUCH");
        assertThat(errorsWith("stopTrigger", "1")).containsExactly("settings.stopTrigger: must be MARK or STRIKE_TOUCH");
    }
}
