import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from generate import Client, Unsupported, normalize


MODELS = Path(os.environ['AWS_MODELS'])
OUTPUT = Path('target/smoke')
PRELOAD = Path(os.environ['EMULATOR_DIR']).resolve() / 'local.mjs'


def discover():
    services = {}
    for line in Path('scripts/services.txt').read_text().splitlines():
        name, module, _ = line.split()
        shapes = json.loads((MODELS / (name + '.json')).read_text())['shapes']
        cases = []
        for shape, operation in shapes.items():
            for test in operation.get('traits', {}).get('smithy.test#smokeTests', []):
                cases.append((shape.split('#')[1], test))
        if cases:
            services[name] = (module, cases)
    if len(services) != 157 or sum(len(cases) for _, cases in services.values()) != 483:
        raise ValueError('Expected 483 smoke tests in 157 services')
    return services


def project(service, module, cases, results):
    root = OUTPUT / 'services' / service
    (root / 'src').mkdir(parents=True, exist_ok=True)
    shapes = json.loads((MODELS / (service + '.json')).read_text())['shapes']
    client = Client(service, module, shapes)
    blocks = []
    for index, (operation, test) in enumerate(cases):
        try:
            blocks.append(client.case(index, operation, test))
        except Unsupported as reason:
            results[index].update(status='unsupported', reason=str(reason))
    if not blocks:
        return None
    manifest = Path('scripts/smoke/Pome.toml.in').read_text().replace('@service@', service)
    (root / 'Pome.toml').write_text(manifest)
    (root / 'Pome.lock').write_bytes(Path(service, 'Pome.lock').read_bytes())
    (root / 'src/main.emel').write_text(client.source(blocks))
    return root


def classify(record, outcome, statuses):
    record.update(actual=outcome, http=statuses)
    expected = record['expect']
    if len(statuses) != 1:
        record.update(status='error', reason='expected one HTTP response')
        return
    http = statuses[0]
    if 'success' in expected:
        matched = outcome == 'success' and 200 <= http < 300
    else:
        wanted = expected['failure'].get('errorId', '').split('#')[-1]
        matched = outcome.startswith('error:') and 400 <= http < 500
        if wanted:
            matched = matched and normalize(outcome[6:]) == normalize(wanted)
    record['status'] = 'passed' if matched else 'failed'
    if outcome in ('transport', 'auth'):
        record['status'] = 'error'
        return
    if record['unsupported_params']:
        record.update(status='unsupported', reason='vendor parameter not configurable')


def run(item):
    service, (module, cases) = item
    results = [dict(service=service, operation=op, id=t['id'], expect=t['expect'],
                    unsupported_params=sorted(set(t.get('vendorParams', {})) - {'region'}))
               for op, t in cases]
    root = project(service, module, cases, results)
    if root:
        commands = [['emela', 'pome', 'install'], ['emela', 'fmt'], ['emela', 'build'],
                    ['node', '--import', str(PRELOAD), 'target/emela/js/main.mjs']]
        with (root / 'build.log').open('w') as log:
            for cmd in commands:
                try:
                    proc = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, timeout=180)
                except subprocess.TimeoutExpired:
                    log.write('Timed out\n')
                    break
                log.write(proc.stdout)
                if cmd[0] == 'node':
                    statuses = []
                    for line in proc.stdout.splitlines():
                        if line.startswith('EMULATOR_HTTP '):
                            statuses.append(int(line.split()[1]))
                        if line.startswith('SMOKE '):
                            _, idx, outcome = line.split(' ', 2)
                            classify(results[int(idx)], outcome, statuses)
                            statuses = []
                if proc.returncode:
                    break
        for record in results:
            if 'status' not in record:
                record.update(status='error', reason=' '.join(cmd[:2]))
    print(service, dict(Counter(r['status'] for r in results)), flush=True)
    return results


def compare(previous, current):
    def index(rows):
        return {(r['service'], r['operation'], r['id']): r for r in rows}

    before, after = index(previous), index(current)
    if before.keys() != after.keys() or len(before) != len(previous) or len(after) != len(current):
        raise ValueError('Baseline and current case IDs differ')
    return [key for key, result in after.items()
            if result['status'] == 'error' or (result['status'] != 'passed' and result != before[key])]


def main():
    if not PRELOAD.is_file():
        raise SystemExit('Missing emulator preload')
    baseline = os.environ.get('SMOKE_BASELINE')
    previous = json.loads(Path(baseline).read_text())['results'] if baseline else None
    services = discover()
    with ThreadPoolExecutor(max_workers=int(os.getenv('JOBS', '4'))) as workers:
        results = [case for group in workers.map(run, services.items()) for case in group]
    summary = Counter(r['status'] for r in results)
    report = OUTPUT / 'results.json'
    report.write_text(json.dumps(dict(summary=summary, results=results), indent=2) + '\n')
    print(report, dict(summary))
    if previous is not None:
        regressions = compare(previous, results)
        for service, op, case in regressions:
            print('REGRESSION', service, op, case)
        print('Regressions:', len(regressions))
        return int(bool(regressions))
    return int(bool(summary['failed'] or summary['error'] or summary['unsupported']))


if __name__ == '__main__':
    raise SystemExit(main())
