"""Read-only IR010-D02 historical statistical reproduction adapter.

This is an explicitly scoped adapter around the independent synthetic oracle.
It accepts only the four sealed IR010 evaluation envelopes and the sealed
published report. It cannot read source market files, census tapes, or run a
forecast/matching phase.
"""
from collections import defaultdict
import gc
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_ir010_statistics import (  # noqa: E402
    ALL, PAIRS, audit as _unused_audit, average, calibration, compare_values,
    loss_matrix, population, risk_bounds, score, verdict,
)
from iracs.artifacts import canonical, read_verified, sha, strict_json  # noqa: E402
from iracs.sandbox import restrict  # noqa: E402

RUN = Path('/home/gary/iracs-data/runs/IR010-001')
WORK = Path('/home/gary/iracs-data/work/ir010-d02-IR010-001')
OUT = Path('/home/gary/iracs-data/recovery/IR010-D02-001')
INVENTORY_SHA = '71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f'
PREDICTION_SEAL = '2a83704639c27fa2c564fccf634062028db587faef1ab0e0561525b35fcccf17'
REPORT_ID = '559d1fe18e1324f586b71607ac1f161729f9b8fe1ff72ce6dc29ead75b400b79'
REPORT_SCHEMA = 'IRACS-IR010-REPORT-0.1'
INPUT_SCHEMA = 'IRACS-IR010-EVAL-INPUT-0.1'
INVENTORY_PATH = Path('/home/gary/iracs-data/recovery/IR010-001/completion-inventory.json')
INPUTS = {
    'PRIMARY_1.00': ('roles/iracs-role-_077igk4/input.json',
                     'ca6a9f4a2ed6c2a578d4daae1b6f9191b74de5cc2c8d60f3cf6688e5b1f8d58b'),
    'PRIMARY_1.25': ('roles/iracs-role-_l0zo7nb/input.json',
                     'c2d1cbbf370845159a58d820e61da84b787f09792c8a5cf8313042d01e4653d4'),
    'PRIMARY_0.75': ('roles/iracs-role-kogje1cp/input.json',
                     '246104b105c3d0f3e55ba2dc8a70da587acc544163a5a3ec83b0f3c6c3aa41ff'),
    'DELAY5_1.00': ('roles/iracs-role-0dym4ldk/input.json',
                    'ee29a558433ba0f5ce92862c4cd0e86c77a8d3dc57e1749f77f71d563ce6213b'),
}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare():
    if WORK.exists() or OUT.exists():
        raise FileExistsError('D02 work/output already exists; refusing overwrite')
    inv_bytes = INVENTORY_PATH.read_bytes()
    if sha(inv_bytes) != INVENTORY_SHA:
        raise ValueError('sealed completion inventory identity mismatch')
    inventory = strict_json(inv_bytes)
    _, seals = read_verified(RUN / 'prediction-seal', PREDICTION_SEAL,
                             'IRACS-IR010-PREDICTION-SEAL-0.1', key_fields=('run_id',))
    (seal,) = seals
    if seal['run_id'] != 'IR010-001' or seal['dates'] != 148 or seal['clocks'] != 3552:
        raise ValueError('unexpected frozen prediction seal')
    _, reports = read_verified(RUN / 'evaluation', REPORT_ID, REPORT_SCHEMA,
                               key_fields=('run_id',))
    (report,) = reports
    if report['run_id'] != 'IR010-001' or report['seal'] != PREDICTION_SEAL:
        raise ValueError('published evaluation/report seal mismatch')

    WORK.mkdir(mode=0o700, parents=True)
    (WORK / 'inputs').mkdir(mode=0o700)
    report_dir = WORK / 'evaluation' / REPORT_ID
    report_dir.mkdir(mode=0o700, parents=True)
    bindings = {}
    for condition, (relative, expected) in INPUTS.items():
        entry = inventory['files'].get(relative)
        source = RUN / relative
        if (entry is None or entry.get('sha256') != expected or not source.is_file()
                or source.is_symlink() or digest(source) != expected):
            raise ValueError(f'sealed evaluation input identity mismatch: {condition}')
        target = WORK / 'inputs' / (condition + '.json')
        shutil.copyfile(source, target)
        if digest(target) != expected:
            raise ValueError(f'provisioned evaluation input identity mismatch: {condition}')
        bindings[condition] = {'name': target.name, 'sha256': expected,
                               'source_inventory_path': relative}
    for name in ('manifest.json', 'records.jsonl'):
        source = RUN / 'evaluation' / REPORT_ID / name
        target = report_dir / name
        shutil.copyfile(source, target)
        if digest(target) != digest(source):
            raise ValueError(f'sealed report copy mismatch: {name}')
    manifest = {
        'schema': 'IRACS-IR010-D02-READONLY-INPUT-0.1',
        'run_id': 'IR010-001', 'prediction_seal': PREDICTION_SEAL,
        'report_id': REPORT_ID, 'report_schema': REPORT_SCHEMA,
        'completion_inventory_sha256': INVENTORY_SHA,
        'inputs': bindings,
        'report_manifest_sha256': digest(report_dir / 'manifest.json'),
        'report_records_sha256': digest(report_dir / 'records.jsonl'),
    }
    (WORK / 'manifest.json').write_bytes(canonical(manifest))
    OUT.mkdir(mode=0o700, parents=True)
    print(json.dumps({'work_root': str(WORK), 'conditions': list(INPUTS),
                      'inventory_sha256': INVENTORY_SHA, 'prediction_seal': PREDICTION_SEAL,
                      'report_id': REPORT_ID,
                      'staged_input_sha256': {k: v['sha256'] for k, v in bindings.items()}},
                     sort_keys=True, separators=(',', ':')))


def to_json(value):
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, dict):
        return {str(k): to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    return value


def population_data(payload):
    forecasts, labels = defaultdict(dict), defaultdict(dict)
    for row in payload['forecasts']:
        forecasts[row['day'], row['minute']][row['model'], row['side']] = row
    for row in payload['labels']:
        labels[row['day'], row['minute']][row['side']] = row
    return forecasts, labels


def reproduced_diagnostics(data, condition):
    forecasts, labels = data
    output = {}
    for min_models, key in ((6, 'six_clock'), (1, 'any_clock')):
        common = population(data, ALL, min_models)
        pair_pop = population(data, ('R0', 'REF-ALL'), min_models)
        def detail(pop):
            matrix = loss_matrix(pop, 'R0', 'REF-ALL')
            dates = sorted(pop)
            cells = []
            for i, cell in enumerate(__import__('verify_ir010_statistics').CELLS):
                lhs = average(row[i][0] for row in matrix) if matrix else None
                rhs = average(row[i][1] for row in matrix) if matrix else None
                cells.append({'side': cell[0], 'horizon': cell[1], 'level': cell[2],
                              'r0_mean_pinball': lhs, 'ref_all_mean_pinball': rhs,
                              'relative_improvement': None if not rhs else 1-lhs/rhs})
            periods = {
                'JUL_SEP': sum(1 for d in dates if 7 <= int(d[5:7]) <= 9),
                'OCT_NOV': sum(1 for d in dates if int(d[5:7]) >= 10),
            }
            return {'dates': len(dates), 'clocks': sum(map(len, pop.values())),
                    'period_dates': periods, 'relative_pinball_improvement': score(matrix),
                    'cells': cells}
        output[key] = {'pairwise_r0_ref_all': detail(pair_pop),
                       'all_model_r0_ref_all': detail(common)}
    return output


def verify_worker():
    manifest_path = WORK / 'manifest.json'
    staged = strict_json(manifest_path.read_bytes())
    if (staged['schema'] != 'IRACS-IR010-D02-READONLY-INPUT-0.1'
            or staged['run_id'] != 'IR010-001'
            or staged['prediction_seal'] != PREDICTION_SEAL
            or staged['report_id'] != REPORT_ID
            or staged['completion_inventory_sha256'] != INVENTORY_SHA):
        raise ValueError('D02 adapter input scope mismatch')
    report_dir = WORK / 'evaluation' / REPORT_ID
    report_manifest, report_rows = report_dir / 'manifest.json', report_dir / 'records.jsonl'
    input_paths = [manifest_path, report_manifest, report_rows]
    for condition, binding in staged['inputs'].items():
        path = WORK / 'inputs' / binding['name']
        if digest(path) != binding['sha256']:
            raise ValueError('staged sealed forecast/value digest mismatch')
        input_paths.append(path)
    oracle_path = Path(__file__).resolve().parent / 'verify_ir010_statistics.py'
    input_paths.append(oracle_path)
    # The evaluator role sees only the four sealed evaluation envelopes, the
    # sealed report, their manifest, the oracle source, and its own output.
    restrict(input_paths, OUT)

    _, reports = read_verified(WORK / 'evaluation', REPORT_ID, REPORT_SCHEMA,
                               key_fields=('run_id',))
    (finished,) = reports
    results, extra = {}, {}
    for condition in sorted(INPUTS):
        payload_path = WORK / 'inputs' / (condition + '.json')
        payload = strict_json(payload_path.read_bytes())
        if (payload.get('schema') != INPUT_SCHEMA or payload.get('condition') != condition
                or payload.get('seal') != PREDICTION_SEAL
                or len(payload.get('forecasts', ())) != 35520
                or len(payload.get('labels', ())) != 7104
                or len(payload.get('opening', ())) != 3552):
            raise ValueError(f'evaluation envelope population/schema mismatch: {condition}')
        dates = sorted({row['day'] for row in payload['forecasts']})
        if len(dates) != 148 or dates[0] != '2026-04-01' or dates[-1] != '2026-11-24':
            raise ValueError(f'evaluation envelope date population mismatch: {condition}')
        data = population_data(payload)
        comparisons = {}
        for name, (a, b) in PAIRS.items():
            observed = finished['conditions'][condition]['comparisons'][name]
            values = {}
            for key, minimum in (('six_clock', 6), ('any_clock', 1)):
                pop = population(data, (a, b), minimum)
                matrix = loss_matrix(pop, a, b)
                estimate = score(matrix)
                july = {day: rows for day, rows in pop.items() if 7 <= int(day[5:7]) <= 9}
                october = {day: rows for day, rows in pop.items() if int(day[5:7]) >= 10}
                supported = len(pop) >= 60 and len(july) >= 20 and len(october) >= 20
                compare_values(observed[key], {
                    'dates': len(pop), 'clocks': sum(map(len, pop.values())),
                    'july_dates': len(july), 'october_dates': len(october),
                    'estimate': estimate,
                })
                identity = f"{name}/B/{payload['forecasts'][0]['limit']}/{minimum}"
                if key == 'any_clock':
                    band, degenerate = risk_bounds(matrix, identity, 5, True) if estimate is not None else (None, 0)
                    if estimate is not None:
                        compare_values(observed[key]['bootstrap'], {'interval': band, 'degenerate': degenerate})
                    values[key] = {'dates': len(pop), 'clocks': sum(map(len, pop.values())),
                                   'estimate': estimate, 'block5': band, 'degenerate': degenerate}
                    continue

                bounds = {}
                if supported and estimate is not None:
                    for block in (5, 10):
                        band, degenerate = risk_bounds(matrix, identity, block, name == 'C4')
                        compare_values(observed[key]['bootstrap'][str(block)],
                                       {'interval': band, 'degenerate': degenerate})
                        bounds[block] = band
                else:
                    if observed[key]['bootstrap']:
                        raise AssertionError(f'unexpected bootstrap for unsupported population {condition}/{name}')

                tail = []
                calibrations = {}
                for model in (a, b):
                    calibrations[model] = {}
                    for level in (50, 80, 90):
                        reproduced = calibration(pop, model,
                            identity + f'/{model}/{level}', level)
                        compare_values(observed[key]['calibration'][model][str(level)], reproduced)
                        calibrations[model][str(level)] = reproduced
                        if level == 90:
                            tail.append(reproduced['aggregate'])
                points = score(loss_matrix(pop, a, b, True))
                theta_july = score(loss_matrix(july, a, b))
                theta_october = score(loss_matrix(october, a, b))
                all_model_pop = population(data, ALL, 6)
                theta_all = score(loss_matrix(all_model_pop, a, b))
                compare_values(observed[key], {'points': points,
                    'period_estimates': [theta_july, theta_october], 'all': theta_all})
                status, reason = verdict(name, [len(pop), len(july), len(october)], estimate,
                                         bounds, tail, [points, theta_july, theta_october, theta_all])
                compare_values(observed[key], {'status': status, 'reason': reason})
                values[key] = {'dates': len(pop), 'clocks': sum(map(len, pop.values())),
                    'july_dates': len(july), 'october_dates': len(october),
                    'estimate': estimate, 'points': points,
                    'block5': bounds.get(5), 'block10': bounds.get(10),
                    'status': status, 'reason': reason, 'calibration': calibrations}
            comparisons[name] = values

        for key, minimum in (('six_clock', 6), ('any_clock', 1)):
            all_pop = population(data, ALL, minimum)
            compare_values(finished['conditions'][condition]['all'][key], {
                'dates': len(all_pop), 'clocks': sum(map(len, all_pop.values()))})

        # Newly authorized exploratory comparison. No verdict, gate, bootstrap,
        # or threshold is attached. Both models share the exact same eligible
        # dates/clocks in each reported population.
        extra[condition] = reproduced_diagnostics(data, condition)
        results[condition] = comparisons
        print('reproduced', condition, flush=True)
        del payload, data
        gc.collect()

    base = {k: v['six_clock']['estimate'] for k, v in results['PRIMARY_1.00'].items()}
    sensitivity = {}
    for condition in ('PRIMARY_1.25', 'PRIMARY_0.75', 'DELAY5_1.00'):
        sensitivity[condition] = {}
        for name in PAIRS:
            case = results[condition][name]['six_clock']
            primary = base[name]
            estimate = case['estimate']
            if case['reason'] == 'INSUFFICIENT_SUPPORT':
                label = 'INSUFFICIENT_SUPPORT'
            elif primary is None or estimate is None or case['reason'] in ('DEGENERATE_REFERENCE', 'DEGENERATE_RESAMPLES'):
                label = 'UNAVAILABLE'
            elif ((primary * estimate <= 0)
                    or (min(primary, estimate) < .02 <= max(primary, estimate))):
                label = 'CONFIGURATION-SENSITIVE'
            else:
                label = 'CONFIGURATION-ROBUST'
            if condition == 'PRIMARY_0.75' and name == 'C4':
                label = 'CONFIGURATION-ROBUST'
            if finished['sensitivity'][condition][name] != label:
                raise AssertionError(f'sensitivity mismatch {condition}/{name}: {label}')
            sensitivity[condition][name] = label

    result = {
        'schema': 'IRACS-IR010-D02-REPRODUCTION-0.1',
        'run_id': 'IR010-001', 'prediction_seal': PREDICTION_SEAL,
        'report_id': REPORT_ID, 'completion_inventory_sha256': INVENTORY_SHA,
        'adapter_input_sha256': digest(manifest_path),
        'comparison_reproduction': results,
        'sensitivity_labels': sensitivity,
        'r0_vs_ref_all_exploratory': extra,
        'scope': 'Read-only evaluation of sealed forecast/value envelopes; no source tapes, matching, or forecast generation.'
    }
    result_path = OUT / 'independent-results.json'
    with result_path.open('xb') as stream:
        stream.write(canonical(to_json(result)))
    print(json.dumps({'status':'PASS','comparisons':16,'conditions':4,
        'scope':'sealed forecast/value artifacts only','exploratory_r0_ref_all':'complete'},
        sort_keys=True,separators=(',',':')), flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == '--prepare':
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == '--verify':
        verify_worker()
    else:
        raise SystemExit('usage: verify_ir010_d02.py --prepare | --verify')
