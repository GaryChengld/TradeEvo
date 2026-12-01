# ODTE-SPX 信用价差打分策略 设计（第一版）

日期：2026-11-29。状态：草稿，待确认。第 2 版：吸收了另一位 reviewer 的意见（见第 17 节）。

## 1. 目的

把 SPX 当天到期（0DTE）的 call / put 信用价差交易写成 TradeEvo 的策略类，先用 `C:\Workspaces\sharedData\ODTE-SPX\rawdata` 的 148 天数据回测，再通过回测一步步改进打分项和参数。

- 系统只给建议，开不开仓由用户决定。
- 第一版刻意做得简单：每类必看数据各一两个打分项，参数都放在 JSON 里，靠回测来完善。第一版不要求赚钱，它是一个可以反复回测、诊断、改进的基线；比策略本身更重要的是回测可靠。
- 回测和实时用同一套判断逻辑：回测就是把每个交易日按 5 分钟一步重放一遍"实时评估"。

## 2. 目标、非目标、反目标

**目标**
- 回测：每天从 0 持仓开始，开盘后每 5 分钟评估一次，模拟开仓、止盈、止损，给出盈亏和统计。
- 实时：给定当天到此刻为止的数据，回答"现在做不做、做哪边、卖哪个行权价"；已有持仓时只回答"要不要平仓"。
- 打分项、分数、门槛、时间窗口、delta、宽度、止盈止损都能在 JSON 里改，不用改程序。
- 每个评估时刻可以留下评估记录（trace），以后用来分析哪些打分项有用（第 10.3 节）。

**非目标（第一版不做）**
- 自动下单、连接券商。
- 用文件里的 `positions` 做回测输入（只在报告里做对照，见第 11 节）。
- 完整的衰竭识别、多笔同时持仓、调整仓位大小。
- 修改 `tradeevo-core`。
- 实验记录系统（假设、对照、结论的存档）。TradeEvo 现有的 `RunManifest` 和 `compare` 已能保证可重复和可比较；实验记录先用 md 文件手写，以后需要再做。

**反目标（即使能跑也算失败）**
- 回测用了评估时刻之后的数据（比如当天的收盘价、`daily_stats`、收盘后才写的 GEX）。这会让回测结果好得不真实。
- 回测和实时的判断逻辑不一样，导致回测结论不能用在实盘建议上。
- 把定价模型的估算价当成真实成交价来解读盈亏，而不说明它的误差。
- 持仓在回测里"消失"：数据缺了、没法估价时，必须有明确的处理和记录（第 8.4 节）。

## 3. 实现方式（已选 A）

| 方式 | 做法 | 取舍 |
|---|---|---|
| **A（已选）** | Java 策略类每 5 分钟算出一组指标（facts）；每个打分项是 JSON 里的一条规则（用现有的 Compare / Between / In / TimeWindow / All / Any / Not），分数写在 `settings` 里 | 改打分项、分数、门槛只改 JSON，回测后调整最快，符合 TradeEvo"规则在 JSON 里、可比较版本"的设计；新指标仍要在 Java 里加 |
| B | 打分写死在 Java 里，只有数值参数在 JSON | 第一版最快，但每次改打分逻辑都要改代码，版本难比较 |
| C | 在核心里加通用"打分"规则类型 | 以后别的策略也能用，但要改 `tradeevo-core`；现在只有这一个策略需要，不值得 |

用户选了 A，因为策略要靠回测不断完善，A 的调整成本最低。reviewer 也同意 A。

## 4. 数据

### 4.1 文件格式（每天一个 `yyyy-MM-dd.json`）

| 路径 | 内容 | 第一版是否使用 |
|---|---|---|
| `market_data.spx.candles_5m[]` | 5 分钟 K 线：`t`、`o`、`h`、`l`、`c`、`v`、`vwap`（**`vwap` 是当日累计 VWAP**，见 4.3） | 用 |
| `market_data.other_indexes_history[]` | 日内序列：`time`、`vix`、`add`（NYSE ADD）、`tick`（NYSE TICK），约每 5 分钟一点，含盘前 | 用 |
| `market_summary.timestamp` | 这份摘要写成的时间（带时区） | 用（判断 GEX 能不能用） |
| `market_summary.gex_data` | GEX：`call_wall`、`put_wall`、`gamma_flip`、`gamma_regime` 等 | 用 |
| `market_summary.premarket`、`previous_day` | 盘前 VIX、期货涨跌（字符串，如 `"+0.50%"`）、前一天数据 | 第一版不用，留给以后 |
| `market_data.spx.daily_stats`、`market_data.spy.daily_stats` | **当天收盘后**的价格、高低、VWAP、RSI、均线 | **不用**（会泄露未来数据） |
| `positions[]` | 用户当天的真实交易 | 回测不用；实时模式用来判断持仓和当天已开仓次数；报告中做对照 |
| `market_summary` 里的 `dealer_positioning`、`options_flow`、`volatility_surface` | 文字描述和比例 | 第一版不用 |

所有时间都是交易所时间（America/New_York）。

### 4.2 每个评估时刻能用的数据（防止偷看未来）

评估时刻记为 T。

- **K 线：** K 线的 `t` 有两种写法（有的以 09:30 开头、有的以 09:35 开头，见 4.3），无法确定 `t` 是开始还是结束时间。为了在两种写法下都不偷看，**只使用 `t ≤ T − 5 分钟` 的 K 线**。代价是在 `t` 表示结束时间的日子里，数据晚 5 分钟。等确认了 `t` 的含义再放宽。
- **日内序列（VIX/ADD/TICK）：** 每个点是那个时刻的快照，使用 `time ≤ T` 的点；某个字段为空的点跳过该字段。16:00 以后的点忽略。
- **GEX：** 只有当 `market_summary.timestamp` 的日期等于文件日期、且时间 ≤ T 时才用；否则 walls 和 `gammaRegime` 算缺失。没有 `timestamp` 的文件也算缺失。（这是我定的从严处理，理由见 4.3。）
- **`daily_stats`：** 任何时刻都不用。
- **历史指标**（30 分钟变化、当日高低点等）只用 T 时可用的观测值，按时间戳查找，不按数组下标。

**数据新鲜度。** 每个必看数值都记下它的来源时间。来源时间离 T 太久就算过期：

| 参数 | 默认 | 说明 |
|---|---|---|
| `maxSpxAgeMinutes` | 10 | SPX 来源时间取所用 K 线的 `t`，按 `T − t` 计算，所以正常情况是 5 分钟 |
| `maxVixAgeMinutes` | 10 | |
| `maxAddAgeMinutes` | 10 | |

每个必看数据的状态是 `VALID`、`MISSING`（没有）、`STALE`（过期）或 `INVALID`（不是有限数字、或不合理，如 SPX ≤ 0、VIX ≤ 0）。只有 `VALID` 的值才放进 facts。

**时间顺序。** 同一天里 K 线 `t` 或日内序列 `time` 重复或乱序时，这一天记为"数据错误"，不评估，在报告里列出。（148 天里有 2 天：04-01 的日内序列是 10:00…11:30 之后才接 9:10、9:30、9:45；04-02 在 09:45 之后出现 09:00。两天都是手工录入的早期数据。）

### 4.3 数据的差异和缺口（148 天的实测）

- K 线有四种标注：09:35–16:00 共 78 根（69 天）、09:30–16:00 共 79 根（59 天）、09:30–15:55 共 78 根（11 天）、09:35–15:55 共 77 根（8 天）。按 4.2 的规则统一处理。
- **K 线 `vwap` 是当日累计值，不是单根 K 线的 VWAP。** 11,595 根 K 线里只有 19% 的 `vwap` 落在那根 K 线的高低范围内，而且午后几乎不动（例如 04-02 15:45–16:00：6554.63、6555.38、6557.11、6557.11，同期 K 线在 6566–6584）。所以直接用最近一根可用 K 线的 `vwap`，不再加权平均。
- **GEX 的写入时间不全是早上。** 138 天在 09:30 或之前，07-13 是 09:33，09-14 是 09:45；但 04-01 是 16:00（收盘后，会偷看未来），04-06 的时间戳是 04-03（前一个交易日的数据），08-19、08-20、08-21 的时间戳都是第二天 08:00，7 天没有 `timestamp`。按 4.2 的规则，这些天的 GEX 都算缺失。08-19 至 08-21 可能只是时间戳写错了；如果你确认是当天早上的数据，可以改成可用。
- 日内序列每天 63–145 个点，从 07:43–09:25 开始；有 286 个点没有 `vix`。ADD 一般从 09:xx 开始，个别天出现 20:xx、21:xx 的时间（按 4.2 忽略）。
- 必看数据的缺失：
  - 没有 VIX 和 ADD：2026-05-05（整个 `other_indexes_history` 缺失）。
  - 没有 call/put wall：04-07、04-08、04-14、04-17、05-05、05-29、06-25。
  - 04-17 的 `market_summary` 是一个字符串而不是对象；04-01 的 `market_summary` 是另一种较早的结构（`gex_data` 在其中，字段名一样）。读取 walls 时按"能找到 `gex_data.call_wall` / `put_wall` 就用，找不到就算缺失"处理。
- 交易日缺文件（17 天，非节假日）：04-10、04-21、04-30、05-08、05-12、07-10、07-17、07-31、11-10 至 11-20。引擎会记入 `missingDates`。
- 97 根 K 线成交量为 0 或空；因为 `vwap` 直接取用，不影响第一版。
- 数字有时是整数、有时是小数；部分字段为 `null`；`volatility_surface` 的百分比早期是字符串（`"17.02%"`）、后期是小数。第一版不用这些字段。

## 5. 运行方式

### 5.1 共同的判断函数

回测和实时调用同一个函数，区别只在于市场数据和交易状态从哪里来：

```
Decision evaluate(MarketSnapshot market, TradingState state, StrategyConfig config)
```

- `MarketSnapshot`：按 4.2 截到时刻 T 的当天数据。
- `TradingState`：当前持仓（可能没有）和当天已开仓次数。
- 结果：`OPEN`、`NO_TRADE`、`HOLD` 或 `CLOSE`，附原因、分数明细和数据质量。

`evaluate` 内部依次做：数据质量检查、算 facts、打分、选行权价、开仓或平仓判断。这些是逻辑上的步骤，不要求每步一个类。

### 5.2 回测（`BACKTEST`）

每个交易日独立处理，开始时 0 持仓、开仓次数 0，文件里的 `positions` 完全忽略。

1. 从 `entryStart`（默认 10:00）到 `exitBy`（默认 15:45），每 `stepMinutes`（默认 5）分钟一个评估时刻 T。
2. 每个 T 调用 `evaluate`。结果是 `OPEN` 就按估算价开仓、开仓次数加 1；是 `CLOSE` 就平仓。
3. 开仓条件之一：T 在开仓窗口 `[entryStart, entryEnd]` 内（**两端都包含**，默认 10:00–15:00，所以 15:00 还能开仓，符合"可以一直看到 3pm"），且开仓次数 < `maxEntriesPerDay`（默认 1）。
4. 一天结束时不留仓：到 `exitBy` 时强制平仓；估不了价时按第 8.4 节处理。

### 5.3 实时（`EVALUATION`）

请求里的数据是当天的文件，只包含到此刻为止的数据。

- 评估时刻 T：请求 `settings.asOf`（`HH:mm`）优先，应设为发出请求的时间；没有给就用数据里最新的时间（K 线最新 `t` 加 5 分钟和日内序列最新 `time` 中**较晚**的那个），并在结果里给出警告。取较晚的那个，停更的数据源才会显示为 `STALE`（第 3 版改动，见第 19 节）。
- `TradingState` 从 `positions` 得到：
  - 持仓：在 T 时持有的价差，即 `entryTime` ≤ T，且 T 时的张数 > 0。T 时的张数 = 现在的 `quantityRemaining`（`CLOSED` 时为 0）加上 `exits[]` 里 `exitTime` 晚于 T 的 `exitQuantity`。`exitTime` 末尾的 `Z` 不是 UTC，按纽约时间读。
  - 当天已开仓次数：`entryTime` 在当天且 ≤ T 的价差个数（包括已平仓的）。这样实时和回测一样受 `maxEntriesPerDay` 约束。
- 只评估这一个时刻，不重放全天。

## 6. 每个时刻算出的指标（facts）

全部只用 4.2 规定的、状态为 `VALID` 的数据。名字就是 JSON 规则里 `field` 用的名字。

| fact | 定义 |
|---|---|
| `time` | T（`HH:mm`），给 TimeWindow 用 |
| `minutesToClose` | 到当天收盘（通常 16:00）的分钟数 |
| `spx` | 最近一根可用 K 线的收盘价 |
| `spxOpen` | 当天第一根 K 线的开盘价 |
| `vwap` | 最近一根可用 K 线的 `vwap`（已是当日累计值） |
| `spxVsVwapPct` | (`spx` − `vwap`) / `vwap` × 100 |
| `changeFromOpenPct` | (`spx` − `spxOpen`) / `spxOpen` × 100 |
| `change30mPct` | `spx` 相对 `t ≤ (所用 K 线的 t) − 30 分钟` 的最近一根 K 线收盘价的变化 % |
| `dayHigh`、`dayLow` | 到目前为止的最高、最低（用可用 K 线的 `h`、`l`） |
| `minutesSinceHigh`、`minutesSinceLow` | 所用 K 线的 `t` 减去创出 `dayHigh`、`dayLow` 那根 K 线的 `t` |
| `emDay` | 开盘时的全天预期波动：`spxOpen` × `vixOpen`/100 × √(390 / (252×390)) |
| `rallyFromLowEm` | (`spx` − `dayLow`) / `emDay` |
| `dropFromHighEm` | (`dayHigh` − `spx`) / `emDay` |
| `vix` | 最近一个有 `vix` 的点 |
| `vixOpen` | 09:30 以后第一个有 `vix` 的点 |
| `vixChange` | `vix` − `vixOpen` |
| `add` | 最近一个有 `add` 的点 |
| `addChange30m` | `add` 相对 `time ≤ (所用点的 time) − 30 分钟` 的最近一个点的变化 |
| `callWall`、`putWall` | `gex_data.call_wall`、`put_wall`（按 4.2 判断能否使用） |
| `gammaRegime` | `gex_data.gamma_regime`（字符串，如 `positive`、`negative`） |
| `distCallWallPts` | `callWall` − `spx` |
| `distPutWallPts` | `spx` − `putWall` |
| `callShortStrike`、`putShortStrike` | 第 8 节选出的两边卖出行权价（每个时刻都先算好） |
| `callShortAboveWall` | `callShortStrike` ≥ `callWall` |
| `putShortBelowWall` | `putShortStrike` ≤ `putWall` |
| `callCredit`、`putCredit` | 第 8 节估算的两边权利金 |

数值缺失时 fact 不放入，引用它的规则结果为 UNKNOWN，按默认 `onUnknown = NO_MATCH` 不得分。

**必看数据检查：** SPX、`vix`、`add`、`callWall` 和 `putWall` 任何一个不是 `VALID`，该时刻不开仓，结果记为"数据不足"并列出每项的状态（如 `add: STALE, 18 min`）。平仓评估只需要 SPX 和 VIX（用来估算价差价格）。

## 7. 开仓评估

### 7.1 打分规则的 JSON 写法

每个打分项是 `rules` 里的一条规则，`action` 表示它给哪边加分：

| `action` | 含义 |
|---|---|
| `GATE` | 硬条件，所有 `GATE` 规则都成立才继续打分。第一版没有 GATE 规则，留给以后（比如"VIX < 30 才做"） |
| `SCORE_CALL` | 成立就给 call 加分 |
| `SCORE_PUT` | 成立就给 put 加分 |
| `SCORE_BOTH` | 成立就给两边都加分 |
| `CLOSE` | 额外的平仓条件，持仓时检查（第一版的配置里没有） |

开仓时间窗口只在 `settings.entryStart` / `entryEnd` 里写一次，不再另写一条 TimeWindow 规则，免得两处不一致。

分数放在 `settings.points`，键是规则名，值是分数（可以是负数，表示扣分）。`validate` 检查：每条 SCORE 规则在 `points` 里都有分数；`points` 里没有多余的键；`action` 只能是上表的值；规则名不重复。

### 7.2 第一版的打分项

| 规则名 | 加给 | 条件 | 分数 |
|---|---|---|---|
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

思路（用户确认的部分）：SPX、VIX、ADD、wall 是必看的四类数据；卖 call 的理由可以是"偏弱"，也可以是"向上趋势衰竭"。卖 put 对称处理（这一点是我的推断）。具体阈值（0.5 个 EM、20 分钟、分数、门槛）都是我定的起点，不是验证过的最优值，要靠回测调整。

### 7.3 决定

1. 不在开仓窗口内、当天开仓次数已满、或已有持仓：不开仓。
2. 必看数据不是 `VALID`、或任一 `GATE` 不成立：不开仓，给出原因。
3. 分别算 `callScore`、`putScore`。
4. 两边都 < `scoreThreshold`：不开仓。
5. 只有一边 ≥ 门槛：开那一边。两边都 ≥ 门槛：开分数高的一边；分数相同则不开仓，原因记为"两边分数相同"。（相同时不开是我定的，因为方向不明确。）
6. 估算价差价格不是有限正数、或减去滑点后的成交权利金 ≤ 0：不开仓，原因记为"估价无效"。
7. 估算权利金 < `minCredit`（默认 0.75）时，在建议里标明"估算权利金低于 0.75"。回测里是否因此不开仓由 `enforceMinCredit` 决定，**默认 false**：用户说明了"决定作用的是打分，价格只是估算"，而且定价模型对 4–7 月明显偏高（第 13 节），强制的话几乎不会开仓。

第 1 条成立时（已有持仓或次数已满），trace 里仍可以记下当时的分数，供以后分析，但不改变决定。

## 8. 行权价、价格和平仓

### 8.1 行权价

- 卖出腿：从现价往虚值方向，按 `strikeStep`（默认 5）点间隔找第一个 |delta| ≤ `shortDelta`（默认 0.10）的行权价。
- 买入腿：再往外 `width` 点（默认 10）。
- delta 用定价模型在该行权价上的 sigma（方案 B，含 skew 和时间项）按 Black-Scholes 计算。**需要在 `com.tradeevo.pricing` 里新增 delta 计算**，现在只有价格没有 delta（见第 14 节）。所有 delta 和价格在输出里都标为"模型估算"。

### 8.2 价格和成本

- 价差价格一律用 `SpreadPricers` 给出的定价模型（默认 Black-Scholes 方案 B），开仓、止盈止损判断、平仓都用它。策略可以在 `settings.pricing` 里覆盖模型参数（已有功能）。
- 成交价：开仓 = 估算价 − `slippage`，平仓 = 估算价 + `slippage`（平仓价下限为 0），`slippage` 默认 0.05（每个价差每次成交）。
- `commission`：每张合约每条腿每次成交的美元数，默认 0。一笔价差开仓和平仓共 4 次腿成交，所以每笔手续费 = 4 × `commission`。到期结算（8.4）不收平仓手续费。
- 每笔 1 张，净盈亏 = (开仓价 − 平仓价) × 100 − 手续费。
- 定价模型和解析后的参数、滑点、手续费的定义都写进 `assumptions`。

### 8.3 平仓（每 5 分钟检查一次）

用户还没有给出固定的平仓规则。第一版按用户 21 笔真实交易的大致做法设默认值，都是参数：

| 条件 | 默认 | 参数 |
|---|---|---|
| 止盈：价差 ≤ 开仓权利金 × `takeProfitFraction` | 0.25（收回 75%） | `takeProfitFraction` |
| 止损：价差 ≥ 开仓权利金 × `stopLossMultiple` | 2.0（亏 1 倍权利金） | `stopLossMultiple` |
| 时间：T ≥ `exitBy` | 15:45 | `exitBy` |

同一时刻多个条件成立时，按止损、止盈、`CLOSE` 规则、时间的顺序记录原因；`CLOSE` 规则平仓的原因记为 `CLOSE_RULE: <规则名>`。T 晚于 `exitBy` 时（只会发生在 `exitBy` 估不了价之后），一律按时间平仓，回测里记为 `TIME_LATE`，即使这时价格已经越过止损或止盈。

### 8.4 持仓时数据缺失

持仓的每次检查需要 SPX 和 VIX 都是 `VALID`，并且估算价差价格是 0 到 `width` 之间的有限数字。

- **平常的检查时刻估不了价：** 这一刻不判断止盈止损，结果是 `HOLD`，原因记为"数据不足"或"估价无效"，下一个时刻再查。
- **到了 `exitBy` 估不了价：** 继续每 5 分钟尝试，到收盘为止，第一次能估价就平仓，原因记为 `TIME_LATE`（并记下晚了几分钟）。
- **到收盘还估不了价：** 用当天最后一根 K 线的收盘价当结算价，按到期价值（内在价值，0 到 `width`）结算，原因记为 `SETTLED_AT_CLOSE`。
- **当天开仓后再也没有任何 SPX：** 记为 `UNRESOLVED`，不计入盈亏合计，单独列出。

这些情况在报告里和正常平仓分开统计。（结算用收盘价近似 SPX 的官方结算价，是我定的；两者通常只差几个点以内。）

### 8.5 配置检查（`validate`）

- 时间都是 `HH:mm`，且 `entryStart < entryEnd < exitBy` ≤ 收盘；`0 < stepMinutes ≤ 390`（再大就跳过整个交易日）。
- `maxEntriesPerDay ≥ 1`；`scoreThreshold > 0`。
- `0 < shortDelta < 0.5`；`width > 0`、`strikeStep > 0`，且 `width` 是 `strikeStep` 的整数倍。
- `0 < takeProfitFraction < 1`；`stopLossMultiple > 1`。
- `slippage ≥ 0`、`commission ≥ 0`、`minCredit ≥ 0`。
- `maxSpxAgeMinutes`、`maxVixAgeMinutes`、`maxAddAgeMinutes` > 0。
- 第 7.1 节的规则和分数检查。

任何一项不符合，`validate` 报错并指出是哪个设置。

## 9. 配置示例（第一版，完整可运行）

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
    "takeProfitFraction": 0.25, "stopLossMultiple": 2.0,
    "slippage": 0.05, "commission": 0,
    "maxSpxAgeMinutes": 10, "maxVixAgeMinutes": 10, "maxAddAgeMinutes": 10,
    "trace": true,
    "points": {
      "call-below-vwap": 2, "call-up-exhaustion": 2, "call-vix-rising": 1, "call-add-weak": 1,
      "call-short-above-wall": 2,
      "put-above-vwap": 2, "put-down-exhaustion": 2, "put-vix-falling": 1, "put-add-strong": 1,
      "put-short-below-wall": 2,
      "positive-gamma": 1
    }
  },
  "rules": [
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
    { "name": "put-above-vwap", "rule": "Compare",
      "params": { "field": "spxVsVwapPct", "operator": ">", "value": 0 }, "action": "SCORE_PUT" },
    { "name": "put-down-exhaustion", "rule": "All", "params": { "rules": [
        { "rule": "Compare", "params": { "field": "dropFromHighEm", "operator": ">=", "value": 0.5 } },
        { "rule": "Compare", "params": { "field": "minutesSinceLow", "operator": ">=", "value": 20 } } ] },
      "action": "SCORE_PUT" },
    { "name": "put-vix-falling", "rule": "Compare",
      "params": { "field": "vixChange", "operator": "<", "value": 0 }, "action": "SCORE_PUT" },
    { "name": "put-add-strong", "rule": "Compare",
      "params": { "field": "add", "operator": ">", "value": 0 }, "action": "SCORE_PUT" },
    { "name": "put-short-below-wall", "rule": "In",
      "params": { "field": "putShortBelowWall", "values": [true] }, "action": "SCORE_PUT" },
    { "name": "positive-gamma", "rule": "In",
      "params": { "field": "gammaRegime", "values": ["positive"] }, "action": "SCORE_BOTH" }
  ]
}
```

数据位置：引擎按 `{data-dir}/{dataset}/{yyyy-MM-dd}.json` 读文件。数据在 `C:\Workspaces\sharedData\ODTE-SPX\rawdata`，所以运行时设 `--tradeevo.data-dir=C:\Workspaces\sharedData\ODTE-SPX`，`dataset` 为 `rawdata`，不用移动文件。

规则参数已核对：`Compare` 用 `field`、`operator`、`value`（或 `otherField`）；`In` 用 `field`、`values`，`values` 可以是字符串、数字或布尔值。All 内部的子规则只需要 `rule` 和 `params`，不需要 `name`（`RuleFactory.createNode`）。

## 10. 输出

回测只给客观数据，不自动下"策略好坏"的结论。

### 10.1 回测指标（metrics）

- 交易：次数、call/put 各几次、每天平均次数、胜率、总盈亏、平均盈亏（期望值）、平均盈利、平均亏损、盈利因子（总盈利 / 总亏损）、最大单笔亏损、最大回撤、最长连亏、平均持仓分钟数、各平仓原因的次数。
- 持仓过程：每笔的最大不利波动（MAE）和最大有利波动（MFE），按 5 分钟检查时的估算价差价格计算。
- **不依赖期权定价的指标**（用来把入场信号好坏和定价误差分开看）：持仓期间 SPX 是否碰到卖出行权价（击穿率）；到 `exitBy` 时 SPX 离卖出行权价的距离，以开仓时 EM 为单位；持仓期间 SPX 向卖出行权价方向的最大移动。
- 分组：按开仓分数、开仓时段（10–11、11–12、12–13、13–14、14–15）、开仓时 VIX 区间（< 15、15–20、20–25、≥ 25）、call/put 分别统计次数、胜率、平均盈亏。
- 数据质量：因数据错误跳过的天数；各必看数据 `MISSING` / `STALE` / `INVALID` 的时刻数；估算权利金低于 `minCredit` 的开仓次数；`TIME_LATE`、`SETTLED_AT_CLOSE`、`UNRESOLVED` 各几笔。

### 10.2 回测明细（details）

- 每笔交易：日期、方向、行权价、开仓时刻和价格、平仓时刻和价格、原因、盈亏、开仓时两边的分数和每个打分项的结果、delta、开仓时的 SPX、VIX，以及各必看数据的来源时间。
- 每天一行摘要：最高 call 分数和 put 分数及出现时刻、是否开仓、不开仓的主要原因。
- `assumptions`：定价模型和解析后的参数（`SpreadPricers` 已提供）、滑点、手续费的定义、每笔 1 张、K 线使用规则（`t ≤ T − 5`）、GEX 使用规则、新鲜度设置、"价格和 delta 为模型估算，非真实成交"。

### 10.3 评估记录（trace）

`settings.trace` 为 true 时，每个评估时刻记一条，包括没开仓的时刻：

```json
{
  "date": "2026-04-02", "time": "11:30",
  "facts": { "spx": 6550.1, "vix": 18.2, "...": "..." },
  "dataQuality": { "spx": { "status": "VALID", "ageMinutes": 5 }, "add": { "status": "STALE", "ageMinutes": 15 } },
  "callScore": 6, "putScore": 2,
  "ruleResults": { "call-below-vwap": "TRUE", "...": "..." },
  "candidateStrikes": { "call": [6610, 6620], "put": [6490, 6480] },
  "estimatedPrices": { "call": 0.62, "put": 0.55 },
  "decision": "OPEN", "side": "CALL", "rejectionReason": null
}
```

有持仓或开仓次数已满时，仍然记分数（决定是 `HOLD` / `NO_TRADE`，不受影响）。148 天 × 约 70 个时刻约 1 万条，量不大。trace 和精简的指标分开存放（具体放法由实现者按现有 `StrategyResult` 决定）。有了 trace，以后可以回答：门槛提高会怎样、晚点进场会不会更好、高分是否真的更赚钱、哪些打分项没用或重复、一天开两笔会怎样。

### 10.4 实时

```json
{
  "asOf": "11:35",
  "decision": "OPEN",
  "side": "CALL",
  "shortStrike": 7430, "longStrike": 7440,
  "estimatedCredit": 0.62, "shortDelta": 0.098,
  "callScore": 6, "putScore": 2, "threshold": 5,
  "items": [ { "rule": "call-below-vwap", "result": "TRUE", "points": 2 }, "..." ],
  "dataQuality": { "spx": "VALID", "vix": "VALID", "add": "VALID", "walls": "VALID" },
  "warnings": ["estimated credit 0.62 is below minCredit 0.75", "prices and deltas are model estimates"]
}
```

`decision` 是 `OPEN`、`NO_TRADE`（附原因）、`HOLD` 或 `CLOSE`（附原因：止盈、止损、时间）。有持仓时给出当前估算价差价格和浮动盈亏。

## 11. 与真实交易对照（只报告，不影响回测）

文件里有 21 笔真实交易（2026-04-02 至 07-30，15 笔 call、6 笔 put，19 笔宽 10 点；13 赢 8 输，合计 −795）。回测结果的 `details` 里附一张对照表。对每笔真实交易，用同一个 `evaluate` 函数在 T = 真实开仓时刻（精确到分钟，不对齐 5 分钟网格）评估一次，假设当时没有持仓：

- 那一天、那个时刻，策略的两边分数和建议是什么，和用户实际的方向是否一致。
- 定价模型在开仓时刻对那个价差的估价，和真实成交价的比。
- 注意：有 2 笔标记为"Take Profit"但实际亏损（05-11 −230、05-15 −100），对照时按盈亏而不是标记统计。

## 12. 检验和防止过拟合

148 天、每天最多 1 笔，有效样本比 148 还少，所以：

- 第一次基线回测跑全部数据，只用来诊断（看数据质量、分数分布、各打分项的作用）。
- 之后调参前先分段：**开发期 2026-04-01 至 08-31，检验期 09-01 至 11-24**（这是我的提议）。注意：定价模型是用 2026-11-02 至 11-19 的报价校准的，落在检验期内，而它决定行权价、成交价和止盈止损。所以检验期只能检验打分的改动（定价固定不变），不能当作整个策略的样本外检验；那需要 11-24 以后的新数据。只在开发期上调参；检验期的结果不参与选参数。检验期一旦被用来做决定，就不再算"没看过的数据"，以后用新收集的数据检验。
- 每次实验只改一个主要想法（或一小组相关改动），成功和失败的都留下记录。
- 看参数稍微变动时结果是否稳定（敏感性），也看换定价参数（比如 ivMultiplier ± 20%）时结论是否不变。

## 13. 已知风险

- **定价对 4–7 月偏高。** 用方案 B 给 21 笔真实交易估价，中位数是实际成交价的 1.76 倍；方案 B 算出的卖出腿 delta 是 0.13–0.31（中位约 0.20），而用户说实际卖在 delta 约 0.10。方案 B 是用 11 月（VIX 17.7–28.5）的报价校准的。后果：按 delta 0.10 选出的行权价比用户实际的更远；估算权利金、止盈止损触发、胜率和盈亏都会偏，不同策略版本之间的相对好坏也可能受影响。盈亏数字在校准之前只能看相对好坏，不能当真实结果；第 10.1 节不依赖定价的指标可以帮助分辨。解决办法是拿到 4–7 月的 0DTE 报价或券商记录的 delta/IV 重新校准（不在本设计范围，不阻挡第一版）。
- **delta 0.10 时权利金很少 ≥ 0.75。** 方案 B 下 11:30 的中位数 call 0.65、put 0.58；148 天里 call 只有 5 天、put 0 天 ≥ 0.75。所以 `enforceMinCredit` 默认关闭。
- **低 VIX 时的定价靠外推。** 很多天 VIX 在 15–17，方案 B 的倍数停在下限 0.35，没有数据验证。
- **样本小。** 见第 12 节。
- **衰竭信号很粗。** 第一版只用"离低点涨了 0.5 个 EM 且 20 分钟没创新高"，要靠回测和用户的例子改进。
- **K 线时间含义未确认。** 4.2 的从严规则让一半左右的日子数据晚 5 分钟。

## 14. 需要的代码（实现阶段，不在本文件范围内写）

- `tradeevo-app/.../strategies/odtespx/`：策略类、数据读取和整理、数据质量检查、facts 计算、打分、行权价选择、开仓和平仓判断、每日重放、输出和 trace。
- `com.tradeevo.pricing`：新增单腿 delta（用与价格相同的 sigma），给选行权价用。不改现有价格的结果。
- 不改 `tradeevo-core`，除非实现时发现真正通用的需要。
- 测试：
  - 每个 fact 的计算（含 K 线两种标注、缺失值、累计 `vwap`）。
  - 不偷看未来：改动 T 之后的 K 线、日内序列，或把 GEX 时间戳改到 T 之后，T 的结果不变或 walls 变为缺失。
  - 数据质量：缺失、过期、非有限数字、重复和乱序时间。
  - 打分与决定（含平分、门槛边界、开仓窗口两端、开仓次数）。
  - 行权价选择；估价无效时不开仓。
  - 止盈止损、强制平仓，以及第 8.4 节的每种缺数据情况。
  - 配置检查的每一条。
  - 实时模式有/无持仓、已平仓的当天交易计入次数；回测与实时在同一时刻结果相同。

## 15. 留给实现者的决定

- 代码内部结构、类名、包内划分（不要过度抽象）。
- 数据目录如何指向 `rawdata`（符合现有 `data-dir/dataset/yyyy-MM-dd.json` 规则即可）。
- 输出 JSON 的细节字段名，以及 trace 放在哪里，只要包含第 10 节列出的内容。

## 16. 以后通过回测完善的方向

每一条都当作要回测检验的假设，不是已经成立的规则。

- 调整每个打分项的阈值和分数、总分门槛、开仓窗口；call 和 put 用不同参数；随时间变化的打分。
- VIX、ADD 的中性区间（比如 |vixChange| < 0.2 不算涨也不算跌）。
- 改进衰竭识别（比如 ADD 背离、冲到 wall 后停滞、VIX 不再跟随）；离 VWAP、离 wall 的距离；gamma 状态分类。
- 加入盘前期货、前一天走势、TICK 等打分项。
- 卖出 delta、宽度、`minCredit`、止盈止损、每天最多开仓次数。
- 根据用户补充的平仓规则修改止盈止损。
- 定价重新校准后，重新检查 `minCredit` 和 `shortDelta` 的组合。

## 17. 第 2 版改动（吸收 reviewer 意见）

- **采纳：** 数据新鲜度和四种数据状态（4.2）；GEX 写入时间检查（4.2、4.3）；共同的 `evaluate` 接口和实时也受 `maxEntriesPerDay` 约束（5.1、5.3）；开仓窗口只写一处、两端包含（5.2、7.1）；配置检查（8.5）；完整的配置示例（9）；持仓时缺数据的处理（8.4）；手续费定义和无效估价不开仓（7.3、8.2）；更多指标、不依赖定价的指标、trace（10）；检验期和防过拟合（12）。
- **按实测修正：** reviewer 问 `vwap` 是不是累计值。查了 148 天的数据，是累计值，原设计的加权公式是错的，已改为直接取用（4.3、6）。
- **没有采纳：** 实验记录系统（第 2 节非目标，先手写 md）。reviewer 的其它建议（第 8 节的研究方向）放进第 16 节，不阻挡第一版。

## 18. 实现说明（实现时定下的细节）

- **`gammaRegime` 归一化。** 5 月以后的 `gamma_regime` 是一段文字（如 "Predominantly negative modeled dealer gamma…"），所以 fact 先归一化：以 `mixed` 或 `neutral` 开头 → `mixed`；否则看 `positive` 和 `negative` 哪个先出现；都没有 → `mixed`。`positive-gamma` 规则因此在全年都能用。
- **时间写法。** 日内序列的 `time` 接受一位数的小时（`9:30`）和全角冒号（`09：00`），这两种在 04-01、04-02 出现过；其它写不对的时间算数据错误。
- **行权价搜索** 最多往外 200 个 `strikeStep`；找不到就那一边没有候选价差，也不给 wall 分。
- **`profitFactor`** 在没有亏损交易时记为 −1（指标不能是无穷大）。
- **只能用 Black-Scholes 模型**（`settings.pricing.model` 设成 `empirical` 会报错），因为选行权价要 delta。`exitBy` 不能晚于定价参数的到期时间（提前收盘日可以在 `settings.pricing.overrides.expiration` 改）。
- **规则统计。** 引擎的 `ruleStats` 也包含持仓期间为 trace 计算的分数，以及第 11 节真实交易对照的评估。
- **实时模式**的 `details` 还包括 `facts`、`candidates`（两边的候选价差）和 `entriesToday`。
- **实时模式的 `items`** 每条规则除了 `rule`、`result`、`points`，还给出：`action`、`side`（call、put、both 或 gate）、`matched`（按 `onUnknown` 处理 UNKNOWN 后是否计分）、`earned`（实际加的分）、`onUnknown`、`condition`（配置里的规则原文）、`facts`（规则用到的每个 fact 在 T 的值，没有时为 null）和 `missingFacts`（缺了哪些 fact，也就是 UNKNOWN 的原因）。每边 `earned` 之和等于 `callScore` / `putScore`。
- **示例配置** 在 `strategies/odte-spx-credit-spread/odte-spx-credit-spread.json`。运行：`java -jar tradeevo-app/target/tradeevo.jar backtest --config strategies/odte-spx-credit-spread/odte-spx-credit-spread.json --from 2026-04-01 --to 2026-11-24 --data-dir C:/Workspaces/sharedData/ODTE-SPX`。开着 trace 时结果文件约 28 MB。

## 19. 第 3 版改动（第二次 review）

- **实时评估的时间。** 没有 `asOf` 时取两个数据源中较晚的时间（原来取较早的）。原来的做法在一个数据源停更时会把时间倒回去，让四小时前的数据看起来是新鲜的。现在停更的数据源显示为 `STALE`，结果还带警告，提醒调用方传 `asOf`。两个数据源同时停更时只有 `asOf` 能发现。
- **实时持仓按 T 判断。** 原来取文件里"现在还开着"的价差，`asOf` 早于开仓时间时也会去评估平仓。现在按第 5.3 节用 `entryTime` 和 `exits[]` 算 T 时是否持有。
- **`CLOSE` 规则生效。** 原来配置检查接受 `CLOSE`，但评估时被忽略。现在持仓时检查，顺序见第 8.3 节；实时结果的 `items` 也列出 `CLOSE` 规则（`side` 为 `close`，没有持仓时结果为空）。
- **`exitBy` 之后一律按时间平仓**（第 8.3 节）。原来 15:50 才能估价、而价格越过止损时会记为 `STOP_LOSS`，没有记晚了几分钟。
- **到 `exitBy` 时离卖出行权价的距离**（第 10.1 节）按 `exitBy` 时能看到的 K 线（`t ≤ exitBy − 5`）计算，不管这笔交易什么时候平仓；字段改名为 `exitByDistanceEm`。原来用的是平仓前最后一根 K 线。
- **`stepMinutes` 上限 390。** 1440 会让回测死循环；重放的时钟也改为按分钟计数，不再依赖 `LocalTime` 在午夜回绕。
- **检验期的限制**写进第 12 节。

## 20. 第 4 版改动（E001：集中校验 VIX，策略第 2 版）

- **原因。** 采集程序有时把别的指数的值写进 `vix` 字段（例如 `vix 478, add 498, tick 492`）。原来只排除 ≤ 0 的值，`vixOpen` 也不检查（A001 D001、A003 D007）。
- **做法。** 读文件时按顺序把当天每个 VIX 点（包括盘前的点）检查一次，只用这个点和它之前的点：
  - 超出 `[vixMin, vixMax]`（默认 5–100）为 `OUT_OF_RANGE`；
  - 和最近一个接受的值相差超过 `maxVixStepChange`（默认 0.5）为 `JUMP`；
  - 紧接在 `JUMP` 之后、和它相差不超过 `maxVixStepChange` 的点为 `NEW_LEVEL`，从这个点起使用新水平，被拒绝的那个点仍然是拒绝；
  - 其余为 `ACCEPTED`，当天第一个点只检查范围。
  - 原始值保留。
- **使用。** `vix`、`vixOpen`（带 `vixOpenTime`）、`vixChange`、`emDay`、选行权价和开平仓定价，都只用接受的点。最新的点被拒绝时，用上一个接受的点，按它自己的时间算新鲜度，超过 `maxVixAgeMinutes` 就是 `STALE`。`vixOpen` 当天不再改写。
- **报告。**
  - `details.vixRejections` 列出每个被拒绝的点，`dataQuality.vix.REJECTED` 统计跳过了被拒绝点的评估步数。
  - 新增指标 `vixRejections`、`stepsUsingEarlierVix`、`holdStepsUsingEarlierVix`、`holdStepsDataInsufficient`。
  - 假设里新增 `assumptions.vixValidation`。
- **已知限制。** 当天没有盘前点时（147 天中有 6 天），范围内的错误首个值会被接受，并作为 `vixOpen`。

## 21. 第 5 版改动（策略第 3 版：只增加诊断指标）

- **原因。** 评审 R003 建议先改进开仓质量；用户选择方案 B：先出只加指标的第 3 版，用 A005 分析，再设计候选（评审 R004、R005 见 `strategies/odte-spx-credit-spread/reviews/`）。
- **做法。** 任何开仓、平仓决策、规则、权重、阈值、原有 fact 都不变，必须与第 2 版正式 run 逐笔一致（已验证：正式 run `20261201-032900-a25a579d` 用 `scripts/compare-diagnostic-runs.py` 比较全部通过，A005；2026-11-30 起第 3 版为正式基线）。只增加：
  - 新 fact：VIX 15/30 分钟变化、ADD 15 分钟变化和严格 30 分钟变化（`addChange30mStrict`）、SPX 30 分钟变化、趋势效率、已实现波动率及其与 VIX 的比值、开盘区间；
  - 每笔交易：`entryFacts`、`entryEmPts`、从开仓到 `exitBy` 的完整观察（`horizon*`、`nearShortBarCount`、`distanceAt*Em`、`close*`）；
  - 运行结果：`details.factCoverage`、`manifest.assumptions.pricingHash`。
- **详细设计。** `docs/superpowers/specs/2026-11-30-odte-spx-v3-diagnostic-facts-design.md`；指标定义和限制见策略 README 的 “Diagnostic facts (version 3)”。
