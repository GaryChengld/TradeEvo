# ODTE-SPX 信用价差打分策略 设计（第一版）

日期：2026-11-29。状态：草稿，待确认。

## 1. 目的

把 SPX 当天到期（0DTE）的 call / put 信用价差交易写成 TradeEvo 的策略类，先用 `C:\Workspaces\sharedData\ODTE-SPX\rawdata` 的 148 天数据回测，再通过回测一步步改进打分项和参数。

- 系统只给建议，开不开仓由用户决定。
- 第一版刻意做得简单：每类必看数据各一两个打分项，参数都放在 JSON 里，靠回测来完善。
- 回测和实时用同一套判断逻辑：回测就是把每个交易日按 5 分钟一步重放一遍"实时评估"。

## 2. 目标、非目标、反目标

**目标**
- 回测：每天从 0 持仓开始，开盘后每 5 分钟评估一次，模拟开仓、止盈、止损，给出盈亏和统计。
- 实时：给定当天到此刻为止的数据，回答"现在做不做、做哪边、卖哪个行权价"；已有持仓时只回答"要不要平仓"。
- 打分项、分数、门槛、时间窗口、delta、宽度、止盈止损都能在 JSON 里改，不用改程序。

**非目标（第一版不做）**
- 自动下单、连接券商。
- 用文件里的 `positions` 做回测输入（只在报告里做对照，见第 11 节）。
- 完整的衰竭识别、多笔同时持仓、调整仓位大小。
- 修改 `tradeevo-core`。

**反目标（即使能跑也算失败）**
- 回测用了评估时刻之后的数据（比如当天的收盘价、`daily_stats`）。这会让回测结果好得不真实。
- 回测和实时的判断逻辑不一样，导致回测结论不能用在实盘建议上。
- 把定价模型的估算价当成真实成交价来解读盈亏，而不说明它的误差。

## 3. 实现方式（已选 A）

| 方式 | 做法 | 取舍 |
|---|---|---|
| **A（已选）** | Java 策略类每 5 分钟算出一组指标（facts）；每个打分项是 JSON 里的一条规则（用现有的 Compare / Between / In / TimeWindow / All / Any / Not），分数写在 `settings` 里 | 改打分项、分数、门槛只改 JSON，回测后调整最快，符合 TradeEvo"规则在 JSON 里、可比较版本"的设计；新指标仍要在 Java 里加 |
| B | 打分写死在 Java 里，只有数值参数在 JSON | 第一版最快，但每次改打分逻辑都要改代码，版本难比较 |
| C | 在核心里加通用"打分"规则类型 | 以后别的策略也能用，但要改 `tradeevo-core`；现在只有这一个策略需要，不值得 |

用户选了 A，因为策略要靠回测不断完善，A 的调整成本最低。

## 4. 数据

### 4.1 文件格式（每天一个 `yyyy-MM-dd.json`）

| 路径 | 内容 | 第一版是否使用 |
|---|---|---|
| `market_data.spx.candles_5m[]` | 5 分钟 K 线：`t`、`o`、`h`、`l`、`c`、`v`、`vwap` | 用 |
| `market_data.other_indexes_history[]` | 日内序列：`time`、`vix`、`add`（NYSE ADD）、`tick`（NYSE TICK），约每 5 分钟一点，含盘前 | 用 |
| `market_summary.gex_data` | 早上写的 GEX：`call_wall`、`put_wall`、`gamma_flip`、`gamma_regime` 等 | 用 |
| `market_summary.premarket`、`previous_day` | 盘前 VIX、期货涨跌（字符串，如 `"+0.50%"`）、前一天数据 | 第一版不用，留给以后 |
| `market_data.spx.daily_stats`、`market_data.spy.daily_stats` | **当天收盘后**的价格、高低、VWAP、RSI、均线 | **不用**（会泄露未来数据） |
| `positions[]` | 用户当天的真实交易 | 回测不用；实时模式用来判断是否有持仓；报告中做对照 |
| `market_summary` 里的 `dealer_positioning`、`options_flow`、`volatility_surface` | 文字描述和比例 | 第一版不用 |

### 4.2 每个评估时刻能用的数据（防止偷看未来）

评估时刻记为 T（交易所时间）。

- **K 线：** K 线的 `t` 有两种写法（有的以 09:30 开头、有的以 09:35 开头，见 4.3），无法确定 `t` 是开始还是结束时间。为了在两种写法下都不偷看，**只使用 `t ≤ T − 5 分钟` 的 K 线**。代价是在 `t` 表示结束时间的日子里，数据晚 5 分钟。（这是我定的，可以改。）
- **日内序列（VIX/ADD/TICK）：** 每个点是那个时刻的快照，使用 `time ≤ T` 的点；某个字段为空的点跳过该字段。
- **GEX：** 早上写好的，全天可用。
- **`daily_stats`：** 任何时刻都不用。

### 4.3 数据的差异和缺口（148 天的实测）

- K 线有四种标注：09:35–16:00 共 78 根（69 天）、09:30–16:00 共 79 根（59 天）、09:30–15:55 共 78 根（11 天）、09:35–15:55 共 77 根（8 天）。按 4.2 的规则统一处理。
- 日内序列每天 63–145 个点，从 07:43–09:25 开始；有 286 个点没有 `vix`。ADD 一般从 09:xx 开始，个别天出现 20:xx、21:xx 的时间，应忽略 16:00 以后的点。
- 必看数据的缺失：
  - 没有 VIX 和 ADD：2026-05-05（整个 `other_indexes_history` 缺失）。
  - 没有 call/put wall：04-07、04-08、04-14、04-17、05-05、05-29、06-25。
  - 04-17 的 `market_summary` 是一个字符串而不是对象；04-01 的 `market_summary` 是另一种较早的结构（`gex_data` 在其中，字段名一样）。读取 walls 时按"能找到 `gex_data.call_wall` / `put_wall` 就用，找不到就算缺失"处理。
- 交易日缺文件（17 天，非节假日）：04-10、04-21、04-30、05-08、05-12、07-10、07-17、07-31、11-10 至 11-20。引擎会记入 `missingDates`。
- 数字有时是整数、有时是小数；部分字段为 `null`；`volatility_surface` 的百分比早期是字符串（`"17.02%"`）、后期是小数。第一版不用这些字段。

## 5. 运行方式

### 5.1 回测（`BACKTEST`）

每个交易日独立处理，开始时 0 持仓，文件里的 `positions` 完全忽略。

1. 从 `entryStart`（默认 10:00）到 `exitBy`（默认 15:45），每 5 分钟一个评估时刻 T。
2. 没有持仓时：若 T 在开仓窗口 `[entryStart, entryEnd]`（默认 10:00–15:00）内，且当天开仓次数 < `maxEntriesPerDay`（默认 1），就做一次"开仓评估"（第 6–7 节）；评估结果是"开仓"就按估算价开仓。
3. 有持仓时：只做"平仓评估"（第 8 节）。
4. 一天结束时不留仓：到 `exitBy` 时强制平仓。

### 5.2 实时（`EVALUATION`）

请求里的数据是当天的文件，只包含到此刻为止的数据。

- 评估时刻 T：请求 `settings.asOf`（`HH:mm`）优先；没有给就用数据里最新的时间（K 线最新 `t` 加 5 分钟和日内序列最新 `time` 中较早的那个）。
- 如果 `positions` 里有未平仓的价差（`status` 不是 `CLOSED`，且 `quantityRemaining > 0`）：只做平仓评估，用这笔持仓的行权价和 `entryPrice`。
- 如果没有：做开仓评估，回答做不做；做的话给出方向、两个行权价、估算权利金、delta、分数明细。
- 只评估这一个时刻，不重放全天。

两种模式调用同一段"在时刻 T 评估"的代码，保证回测和实时一致。

## 6. 每个时刻算出的指标（facts）

全部只用 4.2 规定的数据。名字就是 JSON 规则里 `field` 用的名字。

| fact | 定义 |
|---|---|
| `time` | T（`HH:mm`），给 TimeWindow 用 |
| `minutesToClose` | 到 16:00 的分钟数 |
| `spx` | 最近一根可用 K 线的收盘价 |
| `spxOpen` | 当天第一根 K 线的开盘价 |
| `vwap` | 当日累计 VWAP：Σ(每根 `vwap` × `v`) / Σ`v` |
| `spxVsVwapPct` | (`spx` − `vwap`) / `vwap` × 100 |
| `changeFromOpenPct` | (`spx` − `spxOpen`) / `spxOpen` × 100 |
| `change30mPct` | `spx` 相对 30 分钟前那根 K 线收盘价的变化 % |
| `dayHigh`、`dayLow` | 到目前为止的最高、最低（用可用 K 线的 `h`、`l`） |
| `minutesSinceHigh`、`minutesSinceLow` | 距离创出 `dayHigh`、`dayLow` 那根 K 线的分钟数 |
| `emDay` | 开盘时的全天预期波动：`spxOpen` × `vixOpen`/100 × √(390 / (252×390)) |
| `rallyFromLowEm` | (`spx` − `dayLow`) / `emDay` |
| `dropFromHighEm` | (`dayHigh` − `spx`) / `emDay` |
| `vix` | 最近一个有 `vix` 的点 |
| `vixOpen` | 09:30 以后第一个有 `vix` 的点 |
| `vixChange` | `vix` − `vixOpen` |
| `add` | 最近一个有 `add` 的点 |
| `addChange30m` | `add` 相对 30 分钟前的变化 |
| `callWall`、`putWall` | `gex_data.call_wall`、`put_wall` |
| `gammaRegime` | `gex_data.gamma_regime`（字符串，如 `positive`、`negative`） |
| `distCallWallPts` | `callWall` − `spx` |
| `distPutWallPts` | `spx` − `putWall` |
| `callShortStrike`、`putShortStrike` | 第 7 节选出的两边卖出行权价（每个时刻都先算好） |
| `callShortAboveWall` | `callShortStrike` ≥ `callWall` |
| `putShortBelowWall` | `putShortStrike` ≤ `putWall` |
| `callCredit`、`putCredit` | 第 7 节估算的两边权利金 |

数值缺失时 fact 不放入，引用它的规则结果为 UNKNOWN，按默认 `onUnknown = NO_MATCH` 不得分。

**必看数据检查：** SPX（至少一根可用 K 线）、`vix`、`add`、`callWall` 和 `putWall` 任何一个缺失，该时刻不做开仓评估，结果记为"数据不足"并列出缺了什么。平仓评估只需要 SPX 和 VIX（用来估算价差价格）。

## 7. 开仓评估

### 7.1 打分规则的 JSON 写法

每个打分项是 `rules` 里的一条规则，`action` 表示它给哪边加分：

| `action` | 含义 |
|---|---|
| `GATE` | 硬条件，所有 `GATE` 规则都成立才继续打分 |
| `SCORE_CALL` | 成立就给 call 加分 |
| `SCORE_PUT` | 成立就给 put 加分 |
| `SCORE_BOTH` | 成立就给两边都加分 |
| `CLOSE` | 额外的平仓条件（第一版不用，留给以后） |

分数放在 `settings.points`，键是规则名，值是分数（可以是负数，表示扣分）。`validate` 检查：每条 SCORE 规则在 `points` 里都有分数；`points` 里没有多余的键；`action` 只能是上表的值。

### 7.2 第一版的打分项

| 规则名 | 加给 | 条件 | 分数 |
|---|---|---|---|
| `entry-window` | GATE | `time` 在 `[10:00, 15:00)` | — |
| `call-below-vwap` | call | `spxVsVwapPct < 0` | 2 |
| `call-up-exhaustion` | call | `rallyFromLowEm ≥ 0.5` 且 `minutesSinceHigh ≥ 20` | 2 |
| `call-vix-rising` | call | `vixChange > 0` | 1 |
| `call-add-weak` | call | `add < 0` | 1 |
| `call-short-above-wall` | call | `callShortAboveWall` 为 true | 2 |
| `put-above-vwap` | put | `spxVsVwapPct > 0` | 2 |
| `put-down-exhaustion` | put | `dropFromHighEm ≥ 0.5` 且 `minutesSinceLow ≥ 20` | 2 |
| `put-vix-falling` | put | `vixChange < 0` | 1 |
| `put-add-strong` | put | `add > 0` | 1 |
| `put-short-below-wall` | put | `putShortBelowWall` 为 true | 2 |
| `positive-gamma` | 两边 | `gammaRegime` In `["positive"]` | 1 |

每边最高 9 分。`settings.scoreThreshold` 默认 5。

思路（用户确认的部分）：SPX、VIX、ADD、wall 是必看的四类数据；卖 call 的理由可以是"偏弱"，也可以是"向上趋势衰竭"。卖 put 对称处理（这一点是我的推断）。具体阈值（0.5 个 EM、20 分钟、分数、门槛）都是我定的起点，要靠回测调整。

### 7.3 决定

1. 任一 `GATE` 不成立、或必看数据缺失：不开仓，给出原因。
2. 分别算 `callScore`、`putScore`。
3. 两边都 < `scoreThreshold`：不开仓。
4. 只有一边 ≥ 门槛：开那一边。两边都 ≥ 门槛：开分数高的一边；分数相同则不开仓，原因记为"两边分数相同"。（相同时不开是我定的，因为方向不明确。）
5. 估算权利金 < `minCredit`（默认 0.75）时，在建议里标明"估算权利金低于 0.75"。回测里是否因此不开仓由 `enforceMinCredit` 决定，**默认 false**：用户说明了"决定作用的是打分，价格只是估算"，而且定价模型对 4–7 月明显偏高（第 12 节），强制的话几乎不会开仓。

## 8. 行权价、价格和平仓

### 8.1 行权价

- 卖出腿：从现价往虚值方向，按 5 点间隔找第一个 |delta| ≤ `shortDelta`（默认 0.10）的行权价。
- 买入腿：再往外 `width` 点（默认 10）。
- delta 用定价模型在该行权价上的 sigma（方案 B，含 skew 和时间项）按 Black-Scholes 计算。**需要在 `com.tradeevo.pricing` 里新增 delta 计算**，现在只有价格没有 delta（见第 13 节）。

### 8.2 价格

- 价差价格一律用 `SpreadPricers` 给出的定价模型（默认 Black-Scholes 方案 B），开仓、止盈止损判断、平仓都用它。策略可以在 `settings.pricing` 里覆盖模型参数（已有功能）。
- 成交价：开仓 = 估算价 − `slippage`，平仓 = 估算价 + `slippage`，`slippage` 默认 0.05（每个价差每次成交）。`commission` 默认 0。两者都写进 `assumptions`。（这些默认值是我定的。）
- 每笔 1 张，盈亏 = (开仓价 − 平仓价) × 100。

### 8.3 平仓（每 5 分钟检查一次）

用户还没有给出固定的平仓规则。第一版按用户 21 笔真实交易的大致做法设默认值，都是参数：

| 条件 | 默认 | 参数 |
|---|---|---|
| 止盈：价差 ≤ 开仓权利金 × `takeProfitFraction` | 0.30（收回 70%） | `takeProfitFraction` |
| 止损：价差 ≥ 开仓权利金 × `stopLossMultiple` | 3.0（亏 2 倍权利金） | `stopLossMultiple` |
| 时间：T ≥ `exitBy` | 15:45 | `exitBy` |

同一时刻多个条件成立时，按止损、止盈、时间的顺序记录原因。

## 9. 配置示例（第一版）

```json
{
  "id": "odte-spx-credit-spread",
  "description": "SPX 0DTE call/put credit spread, scored every 5 minutes",
  "strategyClass": "com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy",
  "dataset": "rawdata",
  "settings": {
    "entryStart": "10:00", "entryEnd": "15:00", "exitBy": "15:45", "stepMinutes": 5,
    "maxEntriesPerDay": 1,
    "scoreThreshold": 5,
    "shortDelta": 0.10, "width": 10, "strikeStep": 5,
    "minCredit": 0.75, "enforceMinCredit": false,
    "takeProfitFraction": 0.30, "stopLossMultiple": 3.0,
    "slippage": 0.05, "commission": 0,
    "points": {
      "call-below-vwap": 2, "call-up-exhaustion": 2, "call-vix-rising": 1, "call-add-weak": 1,
      "call-short-above-wall": 2,
      "put-above-vwap": 2, "put-down-exhaustion": 2, "put-vix-falling": 1, "put-add-strong": 1,
      "put-short-below-wall": 2,
      "positive-gamma": 1
    }
  },
  "rules": [
    { "name": "entry-window", "rule": "TimeWindow",
      "params": { "field": "time", "start": "10:00", "end": "15:00" }, "action": "GATE" },
    { "name": "call-below-vwap", "rule": "Compare",
      "params": { "field": "spxVsVwapPct", "operator": "<", "value": 0 }, "action": "SCORE_CALL" },
    { "name": "call-up-exhaustion", "rule": "All", "params": { "rules": [
        { "rule": "Compare", "params": { "field": "rallyFromLowEm", "operator": ">=", "value": 0.5 } },
        { "rule": "Compare", "params": { "field": "minutesSinceHigh", "operator": ">=", "value": 20 } } ] },
      "action": "SCORE_CALL" },
    { "name": "call-vix-rising", "rule": "Compare",
      "params": { "field": "vixChange", "operator": ">", "value": 0 }, "action": "SCORE_CALL" },
    { "name": "call-add-weak", "rule": "Compare",
      "params": { "field": "add", "operator": "<", "value": 0 }, "action": "SCORE_CALL" },
    { "name": "call-short-above-wall", "rule": "In",
      "params": { "field": "callShortAboveWall", "values": [true] }, "action": "SCORE_CALL" },
    { "name": "positive-gamma", "rule": "In",
      "params": { "field": "gammaRegime", "values": ["positive"] }, "action": "SCORE_BOTH" }
  ]
}
```

put 一侧的规则与 call 对称，示例里省略。

数据位置：引擎按 `{data-dir}/{dataset}/{yyyy-MM-dd}.json` 读文件。数据在 `C:\Workspaces\sharedData\ODTE-SPX\rawdata`，所以运行时设 `--tradeevo.data-dir=C:\Workspaces\sharedData\ODTE-SPX`，`dataset` 为 `rawdata`，不用移动文件。

规则参数已核对：`Compare` 用 `field`、`operator`、`value`（或 `otherField`）；`In` 用 `field`、`values`，`values` 可以是字符串、数字或布尔值。

## 10. 输出

### 10.1 回测

- 指标（metrics）：交易次数、call/put 各几次、胜率、总盈亏、平均盈亏、最大单笔亏损、最大回撤、平均持仓分钟数、各平仓原因的次数、因数据不足跳过的天数、估算权利金低于 `minCredit` 的开仓次数。
- 明细（details）：每笔交易的日期、方向、行权价、开仓时刻和价格、平仓时刻和价格、原因、盈亏、开仓时两边的分数和每个打分项是否成立、delta、开仓时的 SPX 和 VIX。
- 每天一行摘要：最高 call 分数和 put 分数及出现时刻、是否开仓、不开仓的主要原因。这样回测后能看出门槛和分数该怎么调。
- `assumptions`：定价模型和解析后的参数（`SpreadPricers` 已提供）、滑点、手续费、每笔 1 张、K 线使用规则（`t ≤ T − 5`）、"价格为模型估算，非真实成交"。

### 10.2 实时

```json
{
  "asOf": "11:35",
  "decision": "OPEN",
  "side": "CALL",
  "shortStrike": 7430, "longStrike": 7440,
  "estimatedCredit": 0.62, "shortDelta": 0.098,
  "callScore": 6, "putScore": 2, "threshold": 5,
  "items": [ { "rule": "call-below-vwap", "result": "TRUE", "points": 2 }, "..." ],
  "warnings": ["estimated credit 0.62 is below minCredit 0.75", "prices are model estimates"]
}
```

`decision` 是 `OPEN`、`NO_TRADE`（附原因）、`HOLD` 或 `CLOSE`（附原因：止盈、止损、时间）。有持仓时给出当前估算价差价格和浮动盈亏。

## 11. 与真实交易对照（只报告，不影响回测）

文件里有 21 笔真实交易（2026-04-02 至 07-30，15 笔 call、6 笔 put，19 笔宽 10 点；13 赢 8 输，合计 −795）。回测结果的 `details` 里附一张对照表。对每笔真实交易，用同一个"在时刻 T 评估"的函数在 T = 真实开仓时刻（精确到分钟，不对齐 5 分钟网格）评估一次，假设当时没有持仓：

- 那一天、那个时刻，策略的两边分数和建议是什么，和用户实际的方向是否一致。
- 定价模型在开仓时刻对那个价差的估价，和真实成交价的比。
- 注意：有 2 笔标记为"Take Profit"但实际亏损（05-11 −230、05-15 −100），对照时按盈亏而不是标记统计。

## 12. 已知风险

- **定价对 4–7 月偏高。** 用方案 B 给 21 笔真实交易估价，中位数是实际成交价的 1.76 倍；方案 B 算出的卖出腿 delta 是 0.13–0.31（中位约 0.20），而用户说实际卖在 delta 约 0.10。方案 B 是用 11 月（VIX 17.7–28.5）的报价校准的。后果：按 delta 0.10 选出的行权价比用户实际的更远；估算权利金和止盈止损触发都会偏。盈亏数字在校准之前只能看相对好坏，不能当真实结果。解决办法是拿到 4–7 月的 0DTE 报价或券商记录的 delta/IV 重新校准（不在本设计范围）。
- **delta 0.10 时权利金很少 ≥ 0.75。** 方案 B 下 11:30 的中位数 call 0.65、put 0.58；148 天里 call 只有 5 天、put 0 天 ≥ 0.75。所以 `enforceMinCredit` 默认关闭。
- **低 VIX 时的定价靠外推。** 很多天 VIX 在 15–17，方案 B 的倍数停在下限 0.35，没有数据验证。
- **样本小。** 148 天、每天最多 1 笔，参数调多了容易过拟合。建议调参时留出一段日期只做检验。
- **衰竭信号很粗。** 第一版只用"离低点涨了 0.5 个 EM 且 20 分钟没创新高"，要靠回测和用户的例子改进。

## 13. 需要的代码（实现阶段，不在本文件范围内写）

- `tradeevo-app/.../strategies/odtespx/`：策略类、facts 计算、打分、行权价选择、平仓、输出。
- `com.tradeevo.pricing`：新增单腿 delta（用与价格相同的 sigma），给选行权价用。不改现有价格的结果。
- 不改 `tradeevo-core`。
- 测试：每个 fact 的计算（含 K 线两种标注、缺失值）、不偷看未来（T 之后的数据改动不影响 T 的结果）、打分与决定（含平分、门槛边界）、行权价选择、止盈止损和强制平仓、实时模式有/无持仓、回测与实时在同一时刻结果相同。

## 14. 留给实现者的决定

- 代码内部结构、类名、包内划分。
- 数据目录如何指向 `rawdata`（符合现有 `data-dir/dataset/yyyy-MM-dd.json` 规则即可）。
- 输出 JSON 的细节字段名，只要包含第 10 节列出的内容。

## 15. 以后通过回测完善的方向

- 调整每个打分项的阈值和分数、总分门槛、开仓窗口。
- 改进衰竭识别（比如 ADD 背离、冲到 wall 后停滞、VIX 不再跟随）。
- 加入盘前期货、前一天走势、TICK 等打分项。
- 根据用户补充的平仓规则修改止盈止损。
- 定价重新校准后，重新检查 `minCredit` 和 `shortDelta` 的组合。
