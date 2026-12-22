"""EXP-V002-A evidence: predeclared partitions, A0 control fidelity gate and treatment evidence package.

Reads recorded JSONL only; no strategy code is run. Money is exact Decimal. Outputs are create-only.

  partitions <original-run> <settlement-mapping.json> <new-output-dir>
  gate       <original-run> <control-output> <new-gate.json>
  report     <original-run> <control-output> <gate.json> <treatment-output> <settlement-mapping.json> <new-output-dir>
"""
import csv
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

D = Decimal
ZERO = D(0)
PROTOCOL_COMMIT = '9c05b49823023e0ec0640f9c210be396ae63f147'
ARMS = ('A1_NO_R2', 'A2_NO_HARVEST', 'A3_HOLD')
WORST_COUNT = 8  # 5% of the 143 trades, rounded up (protocol section 9)
NO_TRADE = ['2026-04-02', '2026-04-07', '2026-04-14', '2026-05-05', '2026-05-18']
CO_TRIGGER = ['2026-' + d for d in (
    '04-29 05-04 05-21 06-05 06-10 06-12 06-17 06-25 07-14 07-30 08-13 09-03 09-14 09-23 09-28 10-20 10-23 10-29'
).split()]
VIX_GAP_1545 = ['2026-04-01', '2026-04-02', '2026-04-20', '2026-04-24', '2026-11-06']
TARGETS = dict(sessions=148, trades=143, noTrade=5, closedByFill=142, settled=1,
               gross=D('-183.688067940800035'), knownFees=D(855), knownFeeAdjusted=D('-1038.688067940800035'),
               maxDrawdown=D('1774.210116872578728'))
REASONS = {'EXIT_HARVEST': 60, 'EXIT_DEEP_BREAK': 65, 'EXIT_DETERIORATION': 16, 'EXIT_SURVIVAL_CAP': 1,
           'EXIT_TIME_SETTLED': 1}
A3_TARGETS = dict(gross=D('4507.4033714133760800'), grossDifference=D('4691.0914393541761150'), knownFees=D(429),
                  fullWidth=8)
SUPPRESSED = {'A1_NO_R2': {'R2'}, 'A2_NO_HARVEST': {'H'}, 'A3_HOLD': {'R1', 'D', 'R2', 'R3', 'H', 'L', 'EXIT_LATE_DATA'}}
RULE_REASON = {'R1': 'EXIT_SURVIVAL_CAP', 'D': 'EXIT_DATA_GAP', 'R2': 'EXIT_DEEP_BREAK', 'R3': 'EXIT_DETERIORATION',
               'H': 'EXIT_HARVEST', 'EXIT_LATE_DATA': 'EXIT_LATE_DATA'}
MARKET_FIELDS = ('origin', 'ruler', 'activity', 'barStatus', 'currentVix', 'sides', 'vwapStatus')
# Decision fields compared by the gate. journalOrdinal and runId are run-specific; entry is the replayed input.
DECISION_FIELDS = ('nominal', 'cutoff', 'reason', 'lifecycleState', 'exit', 'storedEntry', 'positionDiagnostics') + MARKET_FIELDS


def parse(text):
    return json.loads(text, parse_float=D)


def rows(path):
    with open(path, encoding='utf-8') as f:
        return [parse(line) for line in f if line.strip()]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Run:
    """E-0/H rows of one run directory, keyed by date."""

    def __init__(self, root):
        self.root = Path(root)
        self.sessions, self.excluded = {}, {}
        for row in rows(self.root / 'sessions.jsonl'):
            if row.get('variant') == 'E0_H':
                self.sessions[row['date']] = row
            elif 'variant' not in row:
                self.excluded[row['date']] = row['disposition']
        self.decisions = {}
        for row in rows(self.root / 'decisions.jsonl'):
            if row.get('variant') == 'E0_H':
                self.decisions.setdefault(row['date'], []).append(row)
        self.trades = {date: trade(row) for date, row in sorted(self.sessions.items())}


def orders_of(row):
    return (row.get('finalAccounting') or {}).get('orders') or []


def trade(row):
    """None for a session without a position."""
    position = row.get('position')
    if not position:
        return None
    result = row['result']
    closure = result.get('closure')
    orders = orders_of(row)
    costs = [o['costs'] for o in orders]
    fees = sum((c for c in costs if c is not None), ZERO)
    out = dict(date=row['date'], status=result['status'], side=position['pair']['side'],
               shortStrike=position['pair']['shortStrike'], longStrike=position['pair']['longStrike'],
               credit=position['credit'], knownFees=D(fees), assessable=closure is not None and result['status'] == 'COMPLETED')
    if not out['assessable']:
        out.update(reason=None, trigger=None, gross=None, knownFeeAdjusted=None, debit=None, settled=None)
        return out
    out.update(reason=closure['reason'], trigger=closure.get('originalTrigger'), gross=D(closure['gross']),
               knownFeeAdjusted=D(closure['gross']) - fees, debit=closure.get('debit'),
               settled=bool(closure.get('settledExposure')))
    return out


def all_dates(run):
    return sorted(run.sessions)


def session_pnl(run, key):
    """Zero for no-trade sessions; None where a trade cannot be assessed."""
    result = []
    for date in all_dates(run):
        t = run.trades[date]
        result.append((date, ZERO if t is None else t[key]))
    return result


def drawdown(pnl):
    equity = peak = worst = ZERO
    for _, value in pnl:
        equity += value
        peak = max(peak, equity)
        worst = max(worst, peak - equity)
    return worst


def slot_of(nominal):
    h, m = int(nominal[0:2]), int(nominal[3:5])
    return (h * 60 + m - 570) // 5


def holding_checks(run, date):
    return [d for d in run.decisions.get(date, []) if d.get('exit')]


def evaluated(decision):
    return {e['rule']: e['status'] for e in decision['exit']['evaluated']}


def terminal_payoff(t, spot):
    adverse = t['shortStrike'] - spot if t['side'] == 'BULL_PUT' else spot - t['shortStrike']
    return min(D(10), max(ZERO, adverse))


def settlements(path):
    mapping = parse(Path(path).read_text(encoding='utf-8'))['dates']
    return {date: D(row['value']) for date, row in mapping.items() if row.get('value') is not None}


def check(name, expected, actual):
    return dict(item=name, expected=expected, actual=actual, status='PASS' if expected == actual else 'FAIL')


def partitions(run, spots):
    """Reproduce the protocol's predeclared expectations from the original records alone."""
    trades = {d: t for d, t in run.trades.items() if t}
    pnl = session_pnl(run, 'knownFeeAdjusted')
    reasons = {}
    for t in trades.values():
        reasons[t['reason']] = reasons.get(t['reason'], 0) + 1
    exit_fired = {}
    for date, t in trades.items():
        fired = [d for d in holding_checks(run, date) if d['exit']['reason']]
        exit_fired[date] = fired[0]['exit']['fired'] if fired else []
    r2 = [d for d, t in trades.items() if t['reason'] == 'EXIT_DEEP_BREAK']
    co = sorted(d for d in r2 if 'EXIT_DETERIORATION' in exit_fired[d])
    r2_elsewhere = sorted(d for d in trades if d not in r2 and any(
        evaluated(c).get('R2') == 'FIRED' for c in holding_checks(run, d)))
    a3 = {d: (t['credit'] - terminal_payoff(t, spots[d])) * 100 for d, t in trades.items()}
    total = lambda key: sum((t[key] for t in trades.values()), ZERO)
    # Sessions with recorded side observations; no-trade sessions without any observation are outside the count.
    observed = {date: d for date, ds in run.decisions.items() for d in ds
                if d['nominal'].startswith('15:45') and d['sides']}
    vix_gap = sorted(date for date, d in observed.items() if d['currentVix'] is None)
    harvest = sum(1 for t in trades.values() if t['reason'] == 'EXIT_HARVEST')
    checks = [
        check('sessions', TARGETS['sessions'], len(run.sessions)),
        check('trades', TARGETS['trades'], len(trades)),
        check('noTradeDates', NO_TRADE, sorted(d for d, t in run.trades.items() if t is None)),
        check('exitReasons', REASONS, reasons),
        check('closedByFill', TARGETS['closedByFill'], sum(1 for t in trades.values() if not t['settled'])),
        check('settledDates', ['2026-04-01'], sorted(d for d, t in trades.items() if t['settled'])),
        check('gross', TARGETS['gross'], total('gross')),
        check('knownFees', TARGETS['knownFees'], total('knownFees')),
        check('knownFeeAdjusted', TARGETS['knownFeeAdjusted'], total('knownFeeAdjusted')),
        check('maxDrawdown', TARGETS['maxDrawdown'], drawdown(pnl)),
        check('A1 original non-R2', 78, len(trades) - len(r2)),
        check('A1 R2 with R3 co-trigger', 18, len(co)),
        check('A1 R2 alone', 47, len(r2) - len(co)),
        check('A1 co-trigger dates', CO_TRIGGER, co),
        check('R2 condition on a non-R2 exit', [], r2_elsewhere),
        check('A2 original non-harvest', 83, len(trades) - harvest),
        check('A2 original harvest', 60, harvest),
        check('A3 settled positions', 143, len(a3)),
        check('A3 gross', A3_TARGETS['gross'], sum(a3.values(), ZERO)),
        check('A3 known fees', A3_TARGETS['knownFees'], D(3) * len(a3)),
        check('A3 gross difference', A3_TARGETS['grossDifference'], sum(a3.values(), ZERO) - total('gross')),
        check('A3 full-width contracts', A3_TARGETS['fullWidth'],
              sum(1 for d, t in trades.items() if terminal_payoff(t, spots[d]) == 10)),
        check('sessions with observations at 15:45', 144, len(observed)),
        check('VIX undetermined at 15:45', VIX_GAP_1545, vix_gap),
    ]
    return dict(status='PASS' if all(c['status'] == 'PASS' for c in checks) else 'FAIL', checks=checks,
                a3TerminalGross={d: a3[d] for d in sorted(a3)})


def differences(a, b, path=''):
    """Exact comparison; numbers compare by value, so scale and notation do not matter."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            yield from differences(a.get(key), b.get(key), f'{path}.{key}')
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield path + '.length', len(a), len(b)
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, f'{path}[{i}]')
    elif isinstance(a, bool) != isinstance(b, bool) or a != b:
        yield path, a, b


def accounting_view(row):
    """Run-specific journal sequences and ordinals are left out."""
    fa = row.get('finalAccounting') or {}
    view = {k: fa.get(k) for k in ('before', 'after', 'exposure', 'closure', 'entry', 'allowanceUsed', 'causes', 'fills',
                                   'signedProceeds', 'orders', 'superseded', 'originalExitReason', 'transitions')}
    view['fees'] = sorted((f['fee']['fillId'], f['fee']['dollars']) for f in fa.get('feeReceipts') or [])
    return view


def gate(original, control):
    found = []

    def compare(date, part, a, b):
        for path, x, y in differences(a, b, part):
            found.append(dict(date=date, field=path, original=str(x)[:200], control=str(y)[:200]))

    compare('*', 'excludedDates', original.excluded, control.excluded)
    compare('*', 'sessionDates', all_dates(original), all_dates(control))
    for date in sorted(set(original.sessions) & set(control.sessions)):
        a, b = original.sessions[date], control.sessions[date]
        compare(date, 'status', a['result']['status'], b['result']['status'])
        compare(date, 'closure', a['result'].get('closure'), b['result'].get('closure'))
        compare(date, 'position', a.get('position'), b.get('position'))
        compare(date, 'accounting', accounting_view(a), accounting_view(b))
        da, db = original.decisions.get(date, []), control.decisions.get(date, [])
        compare(date, 'decisionCount', len(da), len(db))
        for x, y in zip(da, db):
            for field in DECISION_FIELDS:
                compare(date, f'{x["nominal"]}.{field}', x.get(field), y.get(field))
    trades = {d: t for d, t in control.trades.items() if t}
    totals = []
    if all(t['assessable'] for t in trades.values()):
        total = lambda key: sum((t[key] for t in trades.values()), ZERO)
        # Every unfilled closing order, including the one cancelled at the 16:00 close.
        expired = [(d, o) for d, row in control.sessions.items() for o in orders_of(row)
                   if o['order']['action'] != 'SELL_LIMIT' and not o['filled']]
        totals = [check('sessions', 148, len(control.sessions)), check('trades', 143, len(trades)),
                  check('gross', TARGETS['gross'], total('gross')),
                  check('knownFees', TARGETS['knownFees'], total('knownFees')),
                  check('knownFeeAdjusted', TARGETS['knownFeeAdjusted'], total('knownFeeAdjusted')),
                  check('maxDrawdown', TARGETS['maxDrawdown'], drawdown(session_pnl(control, 'knownFeeAdjusted'))),
                  check('expiredClosingAttempts', ['2026-04-01'] * 3, sorted(d for d, _ in expired))]
    passed = not found and bool(totals) and all(c['status'] == 'PASS' for c in totals)
    return dict(CONTROL_REPLAY_FIDELITY='PASS' if passed else 'FAIL', differenceCount=len(found),
                differences=found[:500], targets=totals,
                comparisonConvention='Exact equality; no tolerance. (Accepted float convention, not applied here: '
                                     '1e-12 absolute plus 1e-12 relative; cushion residual <= 3.33e-16.)',
                permittedExclusions=['runId', 'journalOrdinal', 'receiptSequences', 'lifecycleOrdinal', 'directCause',
                                     'fee runtime sequences', 'decision.entry (replayed input)'])


def first_suppressed(run, date, arm):
    for d in holding_checks(run, date):
        if any(evaluated(d).get(rule) == 'SUPPRESSED_CONDITION_TRUE' for rule in SUPPRESSED[arm]):
            return d
    return None


def order_view(row, before=None):
    return [{k: o[k] for k in ('order', 'filled', 'signed', 'proceeds', 'costs', 'finalAt', 'cancellationAt', 'expiryFired')}
            for o in orders_of(row) if before is None or o['order']['submitted'] < before]


def invariance(control, treated, arm, spots):
    violations, expected = [], []

    def fail(date, category, field, a, b):
        violations.append(dict(arm=arm, date=date, category=category, field=field, control=str(a)[:200],
                               treatment=str(b)[:200]))

    def same(date, category, field, a, b):
        for path, x, y in differences(a, b, field):
            fail(date, category, path, x, y)

    for date in all_dates(control):
        a, b = control.sessions[date], treated.sessions[date]
        ta, tb = control.trades[date], treated.trades[date]
        same(date, 'A', 'position', a.get('position'), b.get('position'))
        first = first_suppressed(treated, date, arm)
        original_reason = ta['trigger'] if ta else None
        co = False
        if ta:
            fired = [d['exit']['fired'] for d in holding_checks(control, date) if d['exit']['reason']]
            co = ta['reason'] == 'EXIT_DEEP_BREAK' and bool(fired) and 'EXIT_DETERIORATION' in fired[0]
        if arm == 'A3_HOLD':
            if ta and tb['assessable']:
                same(date, 'A', 'gross', (tb['credit'] - terminal_payoff(tb, spots[date])) * 100, tb['gross'])
                same(date, 'B', 'label', 'SETTLED_HOLD_COMPARATOR', tb['reason'])
            if any(o['order']['action'] != 'SELL_LIMIT' for o in orders_of(b)):
                fail(date, 'A', 'closingOrder', 'none', 'submitted')
        else:
            affected = ta is not None and (original_reason == ('EXIT_DEEP_BREAK' if arm == 'A1_NO_R2' else 'EXIT_HARVEST')
                                           and not co)
            if not affected:
                same(date, 'A', 'orders', order_view(a), order_view(b))
                same(date, 'A', 'fills', (a.get('finalAccounting') or {}).get('fills'),
                     (b.get('finalAccounting') or {}).get('fills'))
                ca, cb = dict(a['result'].get('closure') or {}), dict(b['result'].get('closure') or {})
                if co and arm == 'A1_NO_R2':
                    same(date, 'B', 'substitution', 'EXIT_DETERIORATION', cb.get('originalTrigger'))
                    expected.append(dict(arm=arm, date=date, difference='EXIT_DEEP_BREAK -> EXIT_DETERIORATION'))
                    for c in (ca, cb):
                        c.pop('reason', None)
                        c.pop('originalTrigger', None)
                same(date, 'A', 'closure', ca, cb)
            elif first is not None:
                same(date, 'A', 'ordersBeforeSuppression', order_view(a, first['cutoff']), order_view(b, first['cutoff']))
        if date == '2026-04-01':
            for key in ('gross', 'knownFees', 'settled'):
                same(date, 'A', key, ta and ta[key], tb and tb[key])
        by_nominal = {d['nominal']: d for d in treated.decisions.get(date, [])}
        same(date, 'C', 'checkTimes', [d['nominal'] for d in control.decisions.get(date, [])], sorted(by_nominal))
        for x in control.decisions.get(date, []):
            y = by_nominal.get(x['nominal'])
            if y is None:
                continue
            at = x['nominal']
            for field in MARKET_FIELDS:
                same(date, 'C', f'{at}.{field}', x.get(field), y.get(field))
            if x.get('exit') and y.get('exit'):
                compare_exit(date, at, arm, x, y, same, fail)
    # Every check while held, including those after the control had already exited.
    for date in all_dates(treated):
        for d in holding_checks(treated, date):
            for rule, status in evaluated(d).items():
                if status == 'FIRED' and rule in SUPPRESSED[arm] and not (
                        arm == 'A1_NO_R2' and d['exit']['inputs']['lateHold']):
                    fail(date, 'B', f"{d['nominal']}.{rule}", 'never FIRED', status)
    return dict(arm=arm, status='PASS' if not violations else 'FAIL', violationCount=len(violations),
                violations=violations[:500], expectedDifferences=expected)


def compare_exit(date, at, arm, x, y, same, fail):
    """Both arms still hold the position at this check, so the states are equivalent."""
    ex, ey = x['exit'], y['exit']
    suppressed = SUPPRESSED[arm]
    for field in ('cushion', 'debit', 'valuationIdentity', 'harvestNumerator', 'harvestDenominator',
                  'baseHarvestNumerator', 'markUnavailable', 'deterioration', 'inputs'):
        same(date, 'C', f'{at}.exit.{field}', ex.get(field), ey.get(field))
    same(date, 'C', f'{at}.positionDiagnostics', x.get('positionDiagnostics'), y.get('positionDiagnostics'))
    sx, sy = evaluated(x), evaluated(y)
    for rule in sorted(set(sx) | set(sy)):
        a, b = sx.get(rule), sy.get(rule)
        late_hold = ex['inputs']['lateHold']
        if rule == 'L':
            if arm == 'A3_HOLD' or ex['reason'] in {RULE_REASON[r] for r in suppressed if r in RULE_REASON}:
                continue
            same(date, 'C', f'{at}.L', a, b)
        elif rule in suppressed and not (arm == 'A1_NO_R2' and late_hold):
            want = {'FIRED': 'SUPPRESSED_CONDITION_TRUE', 'NO_TRIGGER': 'SUPPRESSED_CONDITION_FALSE'}.get(a, a)
            same(date, 'B', f'{at}.{rule}', want, b)
        else:
            same(date, 'C', f'{at}.{rule}', a, b)
    removed = {RULE_REASON[r] for r in suppressed if r in RULE_REASON}
    if arm == 'A1_NO_R2' and ex['inputs']['lateHold']:
        removed = set()
    want = [r for r in ex['fired'] if r not in removed and not (arm == 'A3_HOLD' and r == 'EXIT_TIME')]
    # Removing the only trigger at 15:45 lets the late rule act in the treatment.
    if not (at.startswith('15:45') and not want and ex['fired']):
        same(date, 'C', f'{at}.fired', want, ey['fired'])
    if ex['reason'] not in removed and arm != 'A3_HOLD':
        for field in ('reason', 'hold', 'dataConservative', 'lateConditions'):
            same(date, 'C', f'{at}.{field}', ex.get(field), ey.get(field))


def quantile(values, p):
    position = (len(values) - 1) * D(p)
    low = int(position)
    return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (position - low)


def distribution(values):
    xs = sorted(values)
    if not xs:
        return dict(n=0)
    return dict(n=len(xs), total=sum(xs, ZERO), mean=sum(xs, ZERO) / len(xs), median=quantile(xs, '0.5'),
                minimum=xs[0], q25=quantile(xs, '0.25'), q75=quantile(xs, '0.75'), maximum=xs[-1],
                improved=sum(x > 0 for x in xs), unchanged=sum(x == 0 for x in xs), worsened=sum(x < 0 for x in xs))


def times(run, date):
    """Entry fill to the last closing fill, or to 16:00 ET for a settled position."""
    row = run.sessions[date]
    t = run.trades[date]
    position = row['position']
    fills = (row.get('finalAccounting') or {}).get('fills') or {}
    entry_orders = {o['order']['id'] for o in orders_of(row) if o['order']['action'] == 'SELL_LIMIT'}
    closing = [f['occurred'] for f in fills.values() if f['orderId'] not in entry_orders]
    reference = run.decisions[date][0]
    close = epoch(reference['cutoff']) + (16 * 60 - (slot_of(reference['nominal']) * 5 + 570) - 1) * 60
    end = close if t['settled'] or not closing else max(epoch(c) for c in closing)
    return (end - epoch(position['filled'])) / D(60), end, close


def epoch(text):
    from datetime import datetime
    return D(str(datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp()))


def measures(run):
    trades = [t for t in run.trades.values() if t]
    complete = [t for t in trades if t['assessable']]
    orders = [o for row in run.sessions.values() for o in orders_of(row)]
    fills = [f for row in run.sessions.values() for f in ((row.get('finalAccounting') or {}).get('fills') or {})]
    kfa = [t['knownFeeAdjusted'] for t in complete]
    wins, losses = [v for v in kfa if v > 0], [v for v in kfa if v < 0]
    mean = lambda xs: sum(xs, ZERO) / len(xs) if xs else None
    durations, after_1545, at_close = [], 0, 0
    for t in complete:
        minutes, end, close = times(run, t['date'])
        durations.append(minutes)
        after_1545 += end > close - 14 * 60
        at_close += bool(t['settled'])
    closing = [o for o in orders if o['order']['action'] != 'SELL_LIMIT']
    return dict(
        entries=len(trades), assessable=len(complete), settled=sum(bool(t['settled']) for t in complete),
        closedByFill=sum(not t['settled'] for t in complete), exitOrders=len(closing),
        exitFills=sum(bool(o['filled']) for o in closing),
        unfilledAttempts=sum(not o['filled'] for o in closing),
        expiryTimerFired=sum(bool(o['expiryFired']) and not o['filled'] for o in closing), fillLegs=len(fills),
        gross=sum((t['gross'] for t in complete), ZERO), knownFees=sum((t['knownFees'] for t in trades), ZERO),
        knownFeeAdjusted=sum(kfa, ZERO),
        completeNet='UNAVAILABLE' if len(complete) < len(trades) or any(t['settled'] for t in complete) else sum(kfa, ZERO),
        totalsStatus='COMPLETE' if len(complete) == len(trades) else f'INCOMPLETE ({len(trades) - len(complete)} missing)',
        winRate=D(len(wins)) / len(kfa) if kfa else None, averageWin=mean(wins), averageLoss=mean(losses),
        expectancy=mean(kfa), profitFactor=sum(wins, ZERO) / -sum(losses, ZERO) if losses else None,
        holdingMinutes=distribution(durations), openAfter1545=after_1545, openAtClose=at_close,
        widthAtRiskAtCloseUSD=D(1000) * at_close)


def tails(run):
    complete = [t for t in run.trades.values() if t and t['assessable']]
    full = all(t['assessable'] for t in run.trades.values() if t)
    out = {}
    for key, suffix in (('knownFeeAdjusted', ''), ('gross', 'Gross')):
        ranked = sorted(complete, key=lambda t: (t[key], t['date']))
        count = WORST_COUNT
        sessions = [(d, v) for d, v in session_pnl(run, key) if v is not None]
        out['T1worstTrade' + suffix] = ranked[0][key]
        out['T1worstSession' + suffix] = min(v for _, v in sessions)
        out['T2sumWorst5pct' + suffix] = sum((t[key] for t in ranked[:count]), ZERO)
        out['T3maxDrawdown' + suffix] = drawdown(sessions)
    ranked = sorted(complete, key=lambda t: (t['knownFeeAdjusted'], t['date']))
    losing = -sum((t['knownFeeAdjusted'] for t in complete if t['knownFeeAdjusted'] < 0), ZERO)
    out['T2count'] = WORST_COUNT
    out['T4largeLossCount'] = sum(t['debit'] is not None and t['debit'] >= 4 * t['credit'] for t in complete)
    out['T5fullWidthSettlements'] = sum(bool(t['settled']) and t['debit'] == 10 for t in complete)
    out['worst8LossShare'] = -sum((min(t['knownFeeAdjusted'], ZERO) for t in ranked[:WORST_COUNT]), ZERO) / losing if losing else None
    out['assessability'] = {m: 'ASSESSABLE' if full else 'PARTIALLY_ASSESSABLE' for m in ('T1', 'T2', 'T3', 'T4', 'T5')}
    out['basis'] = 'known-fee-adjusted unless suffixed Gross; unknown settlement charges excluded'
    return out


def leave_one_out(values):
    """values: (session, contribution) over all 148 sessions."""
    total = sum((v for _, v in values), ZERO)
    reduced = [(d, total - v) for d, v in values]
    sign = lambda x: (x > 0) - (x < 0)
    changed = [d for d, v in reduced if sign(v) != sign(total)]
    sizes = sorted((abs(v) for _, v in values), reverse=True)
    absolute = sum(sizes, ZERO)
    return dict(total=total, minimum=min(v for _, v in reduced), maximum=max(v for _, v in reduced),
                signChanges=len(changed), sessionsChangingSign=changed,
                largestShare=sizes[0] / absolute if absolute else None,
                largestFiveShare=sum(sizes[:5], ZERO) / absolute if absolute else None)


def direction(delta):
    return 'IMPROVED' if delta > 0 else 'DETERIORATED' if delta < 0 else 'UNCHANGED'


def paired(control, treated, arm):
    pairs, missing = [], []
    for date, a in control.trades.items():
        if not a:
            continue
        b = treated.trades[date]
        if not b['assessable']:
            missing.append(dict(arm=arm, date=date, status='OUTCOME_UNASSESSABLE', reason=b['status'],
                                controlGross=a['gross'], knownFees=b['knownFees']))
            continue
        affected = bool(differences_exist(order_view(control.sessions[date]), order_view(treated.sessions[date]))
                        or a['settled'] != b['settled'])
        pairs.append(dict(date=date, affected=affected, originalReason=a['reason'], treatmentReason=b['reason'],
                          controlGross=a['gross'], treatmentGross=b['gross'], deltaGross=b['gross'] - a['gross'],
                          controlKnownFees=a['knownFees'], treatmentKnownFees=b['knownFees'],
                          deltaKnownFees=b['knownFees'] - a['knownFees'], controlKfa=a['knownFeeAdjusted'],
                          treatmentKfa=b['knownFeeAdjusted'],
                          deltaKfa=b['knownFeeAdjusted'] - a['knownFeeAdjusted']))
    settled = lambda run: {d: (t['shortStrike'], t['longStrike'], t['side']) for d, t in run.trades.items()
                           if t and t['settled']}
    delta_gross = sum((p['deltaGross'] for p in pairs), ZERO)
    delta_kfa = sum((p['deltaKfa'] for p in pairs), ZERO)
    delta_count = len(settled(treated)) - len(settled(control))
    identical = settled(control) == settled(treated) and arm != 'A3_HOLD'
    summary = dict(
        GROSS_ECONOMIC_DIRECTION='NOT_ASSESSABLE' if missing else direction(delta_gross),
        KNOWN_FEE_ADJUSTED_DIRECTION='NOT_ASSESSABLE' if missing else direction(delta_kfa),
        COMPLETE_NET_ECONOMIC_DIRECTION=direction(delta_kfa) if identical and not missing else 'NOT_ASSESSABLE',
        settledSetsIdentical=identical, totalsStatus='INCOMPLETE' if missing else 'COMPLETE', missing=len(missing),
        deltaKnownFeeAdjusted=delta_kfa, deltaSettlementCount=delta_count,
        conditionalBreakEvenSettlementCharge=delta_kfa / delta_count if delta_kfa > 0 and delta_count > 0 else None,
        closingFillBound='NOT_ESTABLISHED')
    subsets = dict(all=pairs, affected=[p for p in pairs if p['affected']])
    if arm == 'A1_NO_R2':
        subsets['originalR2'] = [p for p in pairs if p['originalReason'] == 'EXIT_DEEP_BREAK']
    for name, subset in subsets.items():
        summary[name] = {k: distribution([p[k] for p in subset]) for k in ('deltaGross', 'deltaKfa')}
    by_date = {p['date']: p for p in pairs}
    loo = {}
    for key, source in (('deltaGross', 'gross'), ('deltaKfa', 'knownFeeAdjusted')):
        loo[key] = leave_one_out([(d, by_date[d][key] if d in by_date else ZERO) for d in all_dates(control)])
        loo['armTotal_' + source] = leave_one_out([(d, v or ZERO) for d, v in session_pnl(treated, source)])
    return pairs, missing, summary, loo


def differences_exist(a, b):
    return next(differences(a, b), None) is not None


OUTCOME_CLASS = {'EXIT_HARVEST': 'Harvest', 'EXIT_SURVIVAL_CAP': 'R1', 'EXIT_DETERIORATION': 'R3',
                 'EXIT_TIME': 'EXIT_TIME', 'EXIT_DEEP_BREAK': '15:50 deep break', 'EXIT_LATE_DATA': 'other late-session exit',
                 'EXIT_DATA_GAP': 'data-conservative exit'}


def transitions(control, treated, arm):
    source = {'A1_NO_R2': 'EXIT_DEEP_BREAK', 'A2_NO_HARVEST': 'EXIT_HARVEST'}[arm]
    matrix = {}
    for date, a in control.trades.items():
        if not a or a['reason'] != source:
            continue
        b = treated.trades[date]
        fired = [d['exit']['fired'] for d in holding_checks(control, date) if d['exit']['reason']]
        group = 'R2 with R3 co-trigger' if arm == 'A1_NO_R2' and 'EXIT_DETERIORATION' in fired[0] else 'primary group'
        outcome = 'unassessable' if not b['assessable'] else 'settlement' if b['settled'] \
            else OUTCOME_CLASS.get(b['trigger'], 'other')
        row = matrix.setdefault((group, outcome), dict(arm=arm, group=group, outcome=outcome, trades=0, dates=[]))
        row['trades'] += 1
        row['dates'].append(date)
    return list(matrix.values())


def suppressed_triggers(control, treated, arm, spots):
    """Per trade with a suppressed true condition: the path from that check to the treatment exit."""
    records, checks = [], []
    for date, b in treated.trades.items():
        first = first_suppressed(treated, date, arm) if b else None
        if first is None:
            continue
        side = 1 if b['side'] == 'BULL_PUT' else -1
        later = [d for d in holding_checks(treated, date) if d['nominal'] >= first['nominal']]
        for d in later:
            x = d['exit']
            checks.append(dict(arm=arm, date=date, nominal=d['nominal'], spot=x['inputs']['spot'], cushion=x['cushion'],
                               debit=x['debit'], reason=x['reason'], statuses=json.dumps(evaluated(d))))
        entry = first['storedEntry']
        entry_slot = slot_of(treated.sessions[date]['position']['entryDecision'])
        entry_sigma = D(str(float(entry['spot']) * float(entry['vix']) / 100 * ((78 - entry_slot) / 19656) ** 0.5))
        start = first['exit']['inputs']['spot']
        spots_after = [d['exit']['inputs']['spot'] for d in later if d['exit']['inputs']['spot'] is not None]
        if b['assessable'] and b['settled']:
            spots_after.append(spots[date])
        debits = [d['exit']['debit'] for d in later if d['exit']['debit'] is not None]
        cushions = [d['exit']['cushion'] for d in later if d['exit']['cushion'] is not None]
        moves = [side * (s - start) for s in spots_after] if start is not None else []
        trigger = next((d for d in later if d['exit']['reason']), None)
        a = control.trades[date]
        records.append(dict(
            arm=arm, date=date, firstSuppressed=first['nominal'], firstSpot=start,
            firstCushion=first['exit']['cushion'], firstDebit=first['exit']['debit'],
            firstActualTrigger=trigger['exit']['reason'] if trigger else None,
            triggerNominal=trigger['nominal'] if trigger else None, outcome=b['reason'],
            additionalMinutes=times(treated, date)[0] - times(control, date)[0] if b['assessable'] else None,
            underlyingLargestFavorable=max(moves + [ZERO]), underlyingLargestAdverse=min(moves + [ZERO]),
            underlyingLastMove=moves[-1] if moves else None,
            underlyingLastMoveOnEntryScale=moves[-1] / entry_sigma if moves else None,
            cushionChange=cushions[-1] - cushions[0] if cushions else None,
            debitMinimum=min(debits) if debits else None, debitMaximum=max(debits) if debits else None,
            debitChange=debits[-1] - debits[0] if debits else None,
            additionalFees=b['knownFees'] - a['knownFees'],
            deltaGross=b['gross'] - a['gross'] if b['assessable'] else None,
            deltaKfa=b['knownFeeAdjusted'] - a['knownFeeAdjusted'] if b['assessable'] else None))
    return records, checks


def coverage(run, arm):
    counts = {}
    for date in all_dates(run):
        for d in holding_checks(run, date):
            for rule, status in evaluated(d).items():
                counts[(rule, status)] = counts.get((rule, status), 0) + 1
                if RULE_REASON.get(rule) == d['exit']['reason'] and status == 'FIRED':
                    counts[(rule, 'PRIMARY')] = counts.get((rule, 'PRIMARY'), 0) + 1
    return [dict(arm=arm, rule=r, status=s, checks=n) for (r, s), n in sorted(counts.items())]


def late_exposure(run, arm):
    out = []
    for date, t in run.trades.items():
        late = [d for d in holding_checks(run, date) if d['nominal'] >= '15:45']
        if late:
            out.append(dict(arm=arm, date=date, checks=len(late), hold=any(d['exit']['hold'] for d in late),
                            reasons=';'.join(d['exit']['reason'] or '-' for d in late), outcome=t['reason'],
                            settled=t['settled']))
    return out


CRITERIA = [
    ('E-M3', 'A3 vs A0', 'No; partial', 'paired-summary.json: A3_HOLD'),
    ('E-M4', 'A2 vs A0', 'No; partial', 'paired-summary.json and tail-summary.json: A2_NO_HARVEST'),
    ('E-M5', 'none', 'No', 'late-exposure.csv (coverage only)'),
    ('E-M7', 'none', 'No', 'late-exposure.csv (occurrence count only)'),
    ('E-H13', 'A0-A2 observations', 'No; partial at most', 'late-exposure.csv'),
    ('Other E-H and E-M; K1-K8', 'none', 'No', 'not addressed'),
]

DICTIONARY = """# EXP-V002-A data dictionary

Money is USD (option points x 100) as exact decimals. Delta is treatment minus control; positive favours the treatment.
`gross`: reconciled fill proceeds plus settlement payoff. `knownFees`: USD 1.50 per filled contract leg.
`knownFeeAdjusted` (Kfa): gross minus known fees; settlement charges are unknown, never zero.
`trade-results.csv`: one row per arm and traded session. `session-results.csv`: 148 rows per arm; a no-trade session is zero.
`paired-trades.csv` and `paired-sessions.csv`: paired differences. `affected`: orders or settlement differ from A0.
`suppressed-triggers.csv`: per trade with a suppressed true condition. Favorable is positive toward the position;
recoveries in underlying points (and on the entry-scale sigma), ordinary cushion and MODEL debit are separate columns.
`coverage-ledger.csv`: rule status counts while holding. PRIMARY also counts inside FIRED.
MODEL marks near the money and late in the day are optimistic; arms that suppress early exits are affected more than A0.
"""


def write_json(path, value):
    with open(path, 'x', encoding='utf-8') as f:
        json.dump(value, f, indent=1, default=str)


def write_csv(path, data):
    with open(path, 'x', encoding='utf-8', newline='') as f:
        if not data:
            f.write('no rows\n')
            return
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def arm_run(output, arm):
    return Run(Path(output) / arm)


def report(original_dir, control_dir, gate_path, treatment_dir, mapping, out):
    accepted = parse(Path(gate_path).read_text(encoding='utf-8'))
    a0 = Path(control_dir) / 'A0_CONTROL'
    if accepted['CONTROL_REPLAY_FIDELITY'] != 'PASS' or accepted['controlSessionsSha256'] != sha256(a0 / 'sessions.jsonl') \
            or accepted['controlDecisionsSha256'] != sha256(a0 / 'decisions.jsonl'):
        raise SystemExit('A0 control fidelity gate has not passed for this control output')
    original, control = Run(original_dir), arm_run(control_dir, 'A0_CONTROL')
    spots = settlements(mapping)
    out = Path(out)
    out.mkdir()
    runs = {'A0_CONTROL': control, **{arm: arm_run(treatment_dir, arm) for arm in ARMS}}
    invariances = [invariance(control, runs[arm], arm, spots) for arm in ARMS]
    trade_rows, session_rows, ledger, late, pairs_all, sessions_paired, missing, matrix, triggers, path_rows = \
        ([] for _ in range(10))
    for arm, run in runs.items():
        trade_rows += [dict(arm=arm, **t) for t in run.trades.values() if t]
        session_rows += [dict(arm=arm, date=d, traded=run.trades[d] is not None, gross=g,
                              knownFeeAdjusted=dict(session_pnl(run, 'knownFeeAdjusted'))[d])
                         for d, g in session_pnl(run, 'gross')]
        ledger += coverage(run, arm)
        late += late_exposure(run, arm)
    summaries, loos = {}, {}
    for arm in ARMS:
        pairs, gaps, summary, loo = paired(control, runs[arm], arm)
        summaries[arm], loos[arm] = summary, loo
        pairs_all += [dict(arm=arm, **p) for p in pairs]
        by_date = {p['date']: p for p in pairs}
        sessions_paired += [dict(arm=arm, date=d, deltaGross=by_date.get(d, {}).get('deltaGross', ZERO),
                                 deltaKfa=by_date.get(d, {}).get('deltaKfa', ZERO),
                                 assessable=not any(g['date'] == d for g in gaps)) for d in all_dates(control)]
        missing += gaps
        if arm != 'A3_HOLD':
            matrix += transitions(control, runs[arm], arm)
        records, checks = suppressed_triggers(control, runs[arm], arm, spots)
        triggers += records
        path_rows += checks
    write_json(out / 'manifest.json', dict(
        experiment='EXP-V002-A', protocolCommit=PROTOCOL_COMMIT,
        classification='RETROSPECTIVE_CONTROLLED_HISTORICAL_MODEL_EXPERIMENT; NOT_INDEPENDENT_VALIDATION',
        originalRun=str(original_dir), controlOutput=str(control_dir), treatmentOutput=str(treatment_dir),
        inputs={str(p): sha256(p) for p in [Path(mapping), Path(gate_path), Path(__file__),
                                            Path(original_dir) / 'sessions.jsonl', Path(original_dir) / 'decisions.jsonl',
                                            *[r.root / n for r in runs.values() for n in ('sessions.jsonl', 'decisions.jsonl')]]}))
    write_json(out / 'arm-definitions.json', {a: sorted(SUPPRESSED.get(a, set())) for a in runs})
    write_json(out / 'partition-reconciliation.json', partitions(original, spots))
    write_json(out / 'control-fidelity.json', accepted)
    write_json(out / 'invariance.json', invariances)
    write_json(out / 'arm-measures.json', {a: measures(r) for a, r in runs.items()})
    write_json(out / 'tail-summary.json', {a: tails(r) for a, r in runs.items()})
    write_json(out / 'paired-summary.json', summaries)
    write_json(out / 'leave-one-session-out.json', loos)
    write_json(out / 'assessability.json', {arm: dict(
        gross=s['GROSS_ECONOMIC_DIRECTION'] != 'NOT_ASSESSABLE' and 'ASSESSABLE' or 'PARTIALLY_ASSESSABLE',
        knownFeeAdjusted=s['KNOWN_FEE_ADJUSTED_DIRECTION'] != 'NOT_ASSESSABLE' and 'ASSESSABLE' or 'PARTIALLY_ASSESSABLE',
        completeNet=s['COMPLETE_NET_ECONOMIC_DIRECTION'] != 'NOT_ASSESSABLE' and 'ASSESSABLE' or 'NOT_ASSESSABLE',
        **tails(runs[arm])['assessability']) for arm, s in summaries.items()})
    for name, data in (('trade-results', trade_rows), ('session-results', session_rows), ('paired-trades', pairs_all),
                       ('paired-sessions', sessions_paired), ('missing-register', missing),
                       ('transition-matrix', matrix), ('suppressed-triggers', triggers),
                       ('suppressed-trigger-checks', path_rows), ('coverage-ledger', ledger), ('late-exposure', late),
                       ('order-fill-reconciliation', reconciliation(runs, spots)),
                       ('criterion-mapping', [dict(criterion=c, arm=a, satisfiesOriginal=s, evidence=e)
                                              for c, a, s, e in CRITERIA])):
        write_csv(out / f'{name}.csv', data)
    preflight = Path(control_dir) / 'input-preflight.json'
    for source in (preflight, Path(control_dir) / 'lifecycle-preflight.json', Path(control_dir) / 'run-manifest.json',
                   Path(treatment_dir) / 'run-manifest.json'):
        if source.exists():
            (out / (source.parent.name + '-' + source.name)).write_bytes(source.read_bytes())
    (out / 'data-dictionary.md').write_text(DICTIONARY, encoding='utf-8')
    (out / 'reproduction.md').write_text(
        'python scripts/v002-exp-a-evidence.py report <original-run> <control-output> <gate.json> '
        '<treatment-output> <settlement-mapping.json> <new-output-dir>\nLifecycle preflight and controlled '
        'verification results are referenced by identity in the engineering report.\n', encoding='utf-8')
    write_json(out / 'SHA256.json', {p.name: sha256(p) for p in sorted(out.iterdir())})
    failed = [i['arm'] for i in invariances if i['status'] != 'PASS']
    if failed:
        raise SystemExit(f'INVARIANCE FAIL, interpretation stops for: {failed}. Evidence preserved in {out}')
    bad = [i for i in reconciliation(runs, spots) if i['status'] != 'PASS']
    if bad:
        raise SystemExit(f'ACCOUNTING RECONCILIATION FAIL for {len(bad)} trades. Evidence preserved in {out}')


def reconciliation(runs, spots):
    """Rebuild gross and known fees from recorded fills and the official settlement value."""
    out = []
    for arm, run in runs.items():
        for date, t in run.trades.items():
            if not t or not t['assessable']:
                continue
            fills = ((run.sessions[date].get('finalAccounting') or {}).get('fills') or {}).values()
            cash = sum((-f['quantity'] * f['price'] for f in fills), ZERO)
            payoff = -terminal_payoff(t, spots[date]) if t['settled'] else ZERO
            gross = (cash + payoff) * 100
            fees = D('1.50') * sum(abs(f['quantity']) for f in fills)
            out.append(dict(arm=arm, date=date, recordedGross=t['gross'], rebuiltGross=gross, recordedFees=t['knownFees'],
                            rebuiltFees=fees, settled=t['settled'],
                            status='PASS' if gross == t['gross'] and fees == t['knownFees'] else 'FAIL'))
    return out


def main(argv):
    if len(argv) == 4 and argv[0] == 'partitions':
        result = partitions(Run(argv[1]), settlements(argv[2]))
        out = Path(argv[3])
        out.mkdir()
        write_json(out / 'partition-reconciliation.json', result)
        for c in result['checks']:
            print(c['status'], c['item'], '' if c['status'] == 'PASS' else f"expected {c['expected']} got {c['actual']}")
        print(result['status'])
        return 0 if result['status'] == 'PASS' else 1
    if len(argv) == 4 and argv[0] == 'gate':
        control = Path(argv[2]) / 'A0_CONTROL'
        result = gate(Run(argv[1]), Run(control))
        manifest = Path(argv[2]) / 'run-manifest.json'
        result.update(controlSessionsSha256=sha256(control / 'sessions.jsonl'),
                      controlDecisionsSha256=sha256(control / 'decisions.jsonl'),
                      controlSourceCommit=parse(manifest.read_text(encoding='utf-8'))['sourceCommit'])
        write_json(argv[3], result)
        print(result['CONTROL_REPLAY_FIDELITY'], result['differenceCount'], 'differences')
        return 0 if result['CONTROL_REPLAY_FIDELITY'] == 'PASS' else 1
    if len(argv) == 7 and argv[0] == 'report':
        report(*argv[1:])
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
