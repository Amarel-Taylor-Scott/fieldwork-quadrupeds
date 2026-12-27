"""Chronological prediction from hand-marked, visible observations in one shot."""
from argparse import ArgumentParser
from decimal import Decimal
from fractions import Fraction as Q
from itertools import groupby
from pathlib import Path
from statistics import mean

from studies import flight, trail
from studies.store import create
from tools.grid import GridLedger, NodeGrid
from tools.settings import ROOT, CFG, configure, digest, encode, file_hash, read


def protocol():
    take, spec, _ = trail.settings()
    plan = configure('forecast')[1]['forecast']
    split = plan['split']
    if not (take['first'] < split['trainingEnd'] < split['validationStart'] < take['fitEnd']
            < take['reviewStart'] <= take['last']):
        raise ValueError('Invalid chronology')
    if sorted(set(plan['horizons'])) != plan['horizons'] or min(plan['horizons']) <= 0:
        raise ValueError('Positive unique horizons required')
    if plan['maxSeparation'] <= 0 or any(Q(k) < 0 for k in plan['penalties']):
        raise ValueError('Invalid separation or penalty')
    if len(plan['families']) != len(plan['legs']) or len(plan['legs']) != len(spec['parts']):
        raise ValueError('Inconsistent limb identities')
    return plan, take, dict(early=spec['swing']['inputs'], later=spec['recovery']['later'])


def load(part):
    plan, take, files = protocol()
    limits = dict(early=(take['first'], take['fitEnd']), later=(take['reviewStart'], take['last']))
    filename = files[part]
    path = ROOT / 'studies/marks' / filename
    if file_hash(path) != plan['inputs'][part]:
        raise ValueError('Changed source file ' + filename)
    rows = flight.marks(filename, *limits[part])
    if not all(0 <= r['x'] < take['width'] and 0 <= r['y'] < take['height'] for r in rows):
        raise ValueError('Point outside source image')
    return rows


def bursts(rows, separation):
    """Group by leg and gaps in its own observation times."""
    for _, values in groupby(sorted(rows, key=lambda r: r['leg']), key=lambda r: r['leg']):
        group = []
        for row in values:
            if group and row['frame'] - group[-1]['frame'] > separation:
                yield group
                group = []
            group.append(row)
        if group:
            yield group


def partition(rows, plan, take):
    if any(not take['first'] <= r['frame'] <= take['fitEnd'] for r in rows):
        raise ValueError('Out-of-period observation in training')
    train, validation, excluded = [], [], []
    for group in bursts(rows, plan['maxSeparation']):
        block = (train if group[-1]['frame'] <= plan['split']['trainingEnd']
                 else validation if group[0]['frame'] >= plan['split']['validationStart']
                 else excluded)
        block.extend(group)
    return train, validation, excluded


def origins(rows, plan):
    """One forward pass. A prefix makes exactly the same predictions on its own."""
    state = {}
    for row in sorted(rows, key=lambda r: (r['frame'], r['leg'])):
        leg, t = row['leg'], row['frame']
        point = [row['x'], row['y']]
        last, previous, first = state.get(leg, (None, None, t))
        if last is not None:
            if t <= last:
                raise ValueError('Duplicate observation')
            if t - last > plan['maxSeparation']:
                first = t
            if t - last == 1:
                yield dict(leg=leg, origin=t, start=point, previous=previous, age=t-first,
                           family=plan['families'][leg], dx=point[0]-previous[0],
                           dy=point[-1]-previous[-1])
        state[leg] = (t, point, first)


def windows(rows, plan, horizon):
    # A missing intermediate point is never read or interpolated. Target availability
    # selects scored rows only, after causal features are built.
    targets = {(r['leg'], r['frame']):[r['x'], r['y']] for r in rows}
    return [(origin, targets[key]) for origin in origins(rows, plan)
            if (key := (origin['leg'], origin['origin'] + horizon)) in targets]


def dot(a, b):
    return sum((x*y for x, y in zip(a, b, strict=True)), Q(0))


def solve(gram, rhs):
    """Exact elimination of a positive-definite system with one column per output."""
    table = [r + list(b) for r, b in zip(gram, rhs, strict=True)]
    for j in range(len(table)):
        pivot = table[j][j]
        if not pivot:
            raise ArithmeticError('Singular fit')
        table[j] = [q / pivot for q in table[j]]
        for i, row in enumerate(table):
            if i != j and row[j]:
                table[i] = [v - row[j]*q for v, q in zip(row, table[j], strict=True)]
    return [row[len(gram):] for row in table]


def fit(data, names, penalty):
    """Regress future displacement directly. Standardization only sees training inputs."""
    if not data:
        raise ValueError('No training windows')
    columns = {}
    for name in names:
        values = [Q(origin[name]) for origin, _ in data]
        centre = mean(values)
        if min(values) != max(values):
            columns[name] = (centre, [v - centre for v in values])
    cols = [[Q(1)] * len(data)] + [x for _, x in columns.values()]
    targets = list(zip(*[[b-a for a,b in zip(o['start'], target, strict=True)]
                         for o, target in data]))
    gram = [[dot(a, b) for b in cols] for a in cols]
    for j in range(1, len(gram)):
        gram[j][j] *= 1 + Q(penalty)
    weights = solve(gram, [[dot(a, b) for b in targets] for a in cols])
    return {k:v[0] for k,v in columns.items()}, weights


def predict(model, origin):
    centres, weights = model
    inputs = [Q(1)] + [origin[name]-centre for name, centre in centres.items()]
    return [v + dot(inputs, w) for v, w in zip(origin['start'], zip(*weights), strict=True)]


def distance(point, target):
    diff = [a-b for a,b in zip(point, target, strict=True)]
    square = dot(diff, diff)
    return (Decimal(square.numerator)/square.denominator).sqrt()


def candidates(plan):
    spec = read(CFG/'grid.json')
    # Keep the project ledger and transitions. This experiment owns its three axes.
    axes = dict(frames=plan['horizons'], packet=list(plan['features']), penalty=plan['penalties'])
    spec.update(schema_id=digest(plan), constraints=[],
                axes={k:dict(kind='choice', choices=v, default=v[0]) for k,v in axes.items()})
    grid = NodeGrid(spec)
    return grid, GridLedger(grid)


def rounded(value, plan):
    return round(float(value), plan['digits'])


def select():
    plan, take, files = protocol()
    early = load('early')
    training, validation, excluded = partition(early, plan, take)
    grid, ledger = candidates(plan)
    chosen = []
    for h in plan['horizons']:
        xs = windows(training, plan, h)
        check = windows(validation, plan, h)
        trials = []
        for packet, names in plan['features'].items():
            penalties = plan['penalties'] if names else plan['penalties'][:1]
            for penalty in penalties:
                cell = grid.cell(dict(frames=h, packet=packet, penalty=penalty))
                key = ledger.register(cell, plan['version'])
                for stage in ('applicable', 'proposed', 'dispatched'):
                    ledger.advance(key, stage)
                model = fit(xs, names, penalty)
                loss = mean(distance(predict(model, o), target) for o, target in check)
                ledger.advance(key, 'evaluated', dict(validationPx=rounded(loss, plan)))
                trials.append((loss, key, cell))
        loss, key, cell = min(trials, key=lambda r:r[0])
        if fit(xs, plan['features'][cell['packet']], cell['penalty']) != fit(
                list(reversed(xs)), plan['features'][cell['packet']], cell['penalty']):
            raise ArithmeticError('Inconsistent refit')
        ledger.advance(key, 'verified')
        chosen.append(dict(**cell, training=len(xs), validation=len(check), refit=len(windows(early,plan,h)),
                           validationPx=rounded(loss, plan), cellId=key))
    return dict(version=plan['version'], protocol=digest(plan), source=files['early'],
                earlySha256=plan['inputs']['early'], observations=len(early),
                implementation=file_hash(Path(__file__)), grid=file_hash(CFG/'grid.json'),
                take=digest(take), split=dict(training=len(training), validation=len(validation),
                                            excluded=len(excluded)), chosen=chosen, ledger=ledger.to_records())


def describe(results, methods, plan):
    errors = {name:[distance(row[name],row['actual']) for row in results] for name in methods}
    return dict(count=len(results),
                maePx={k:rounded(mean(v),plan) for k,v in errors.items()},
                worseThan={k:sum(a>b for a,b in zip(errors['learned'],v,strict=True))
                           for k,v in errors.items() if k!='learned'},
                worst=max((dict(errorPx=rounded(e,plan),leg=row['leg'],frame=row['frame'])
                           for row,e in zip(results,errors['learned'],strict=True)),key=lambda r:r['errorPx']))


def score(plan, cell, early, later):
    h = cell['frames']
    xs = windows(early, plan, h)
    model = fit(xs, plan['features'][cell['packet']], cell['penalty'])
    drift = fit(xs, [], cell['penalty'])
    predictions = []
    for o, actual in windows(later, plan, h):
        velocity = [x+h*(x-y) for x,y in zip(o['start'],o['previous'],strict=True)]
        row = {k:o[k] for k in ('leg','origin','start','previous','age')}
        predictions.append(dict(**row,frame=o['origin']+h, actual=actual, hold=o['start'],
                                velocity=velocity, drift=predict(drift,o), learned=predict(model,o)))
    methods = ('learned','velocity','hold','drift')
    metrics = describe(predictions, methods, plan)
    by_leg = []
    for i in range(len(plan['legs'])):
        values = [r for r in predictions if r['leg'] == i]
        by_leg.append(describe(values, methods, plan) if values else None)
    for row in predictions:
        for name in ('learned','drift'):
            row[name] = [rounded(x, plan) for x in row[name]]
    return dict(frames=h, **metrics, byLeg=by_leg, rows=predictions)


def review(selection):
    if selection != select():
        raise ValueError('Selection differs from early-only replay')
    plan, take, files = protocol()
    early = load('early')
    later = load('later')
    result = [score(plan, cell, early, later) for cell in selection['chosen']]
    return dict(fps=take['rate'], legs=plan['legs'], selection=selection,
                selectionSha256=digest(selection), horizons=result, laterMarks=len(later),
                source=dict(credit=take['credit'], name=take['name'], url=take['source'],
                            resolution=[take['width'],take['height']], recordingSha256=take['sha256'],
                            marks=files, sha256=plan['inputs']))


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--select', type=Path, help='Write selection using early data only')
    mode.add_argument('--review', type=Path, help='Check saved selection and evaluate later data')
    parser.add_argument('--out', type=Path, help='New review file')
    args = parser.parse_args()
    if args.select:
        result = select()
        create(args.select, encode(result))
        print('Selection', digest(result), result['chosen'])
        return
    if args.review:
        if not args.out:
            parser.error('Use --out for a fresh review file')
        result = review(read(args.review))
        create(args.out, encode(result))
    else:
        if args.out:
            parser.error('Use --review before --out')
        saved = ROOT / protocol()[0]['output']
        result = review(read(saved)['selection'])
        if saved.read_bytes() != encode(result):
            raise ValueError('Saved evidence differs from replay')
    print('Report', digest(result))
    for horizon in result['horizons']:
        print(horizon['frames'], 'frames', horizon['count'], 'windows', horizon['maePx'])


if __name__ == '__main__':
    main()
