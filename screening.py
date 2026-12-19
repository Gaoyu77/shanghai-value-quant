"""Rebuild point-in-time eligibility, style ranks and financial screens."""
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / 'inputs'
OUT = ROOT / 'results'
FIELDS = 'code date signal rank base tiny eligible pb improve entry yield_cf'.split()


def returns(segment):
    return pd.read_csv(INPUT / f'{segment}_returns.csv.gz', index_col='day',
                       float_precision='round_trip')


def universe():
    frames = []
    for segment in ('history', 'late', 'dec'):
        x = pd.read_csv(INPUT / f'{segment}.csv.gz', float_precision='round_trip')
        age = (pd.to_datetime(x.signal) - pd.to_datetime(x.ipo)).dt.days
        status = x.end.isna() | x.end.fillna('').gt(x.signal)
        x = x[age.ge(120) & status & x.traded & x.raw_ok & x.official_ok
              & x.pb.gt(0) & x['size'].gt(0)].copy()
        daily = returns(segment)
        vol = daily.rolling(20, min_periods=20).std(ddof=1)
        hist = daily.rolling(60, min_periods=60).count()
        i = daily.index.get_indexer(x.signal)
        j = daily.columns.get_indexer(x.code)
        assert i.min() >= 0 and j.min() >= 0
        x['vol'] = vol.to_numpy()[i, j]
        x = x.loc[x.vol.gt(0) & (hist.to_numpy()[i, j] == 60)]
        frames.append(x[['date','signal','code','pb','size','vol']])
    x = pd.concat(frames,ignore_index=True).sort_values(['date','code'])
    assert not x.duplicated(['date','code']).any() and (x.signal < x.date).all()
    r = x.groupby('date')[['pb','size','vol']].rank(method='average',pct=True)
    # Keep the original arithmetic order and stable security-code tie break.
    x['score'] = (r.pb+r['size'])*(1-1/3)/2 + r.vol*(1/3)
    x['tiny'] = x.groupby('date')['size'].rank(method='first',pct=True).le(.1)
    x['rank'] = x.groupby('date').score.rank(method='first').astype(int)
    return x.sort_values(['date','rank']).reset_index(drop=True)


def qualify(wide):
    facts = pd.read_csv(INPUT/'statements.csv')
    risk = pd.read_csv(INPUT/'risk_intervals.csv')
    reviews = pd.read_csv(INPUT/'risk_reviews.csv')
    rows = []
    for s in wide.signal.unique():
        active = risk.opened.lt(s) & risk.closed.ge(s) & risk['first'].le(s) & risk['last'].ge(s)
        rows.extend((s,c) for c in risk.loc[active,'code'])
    blocked = pd.concat([reviews,pd.DataFrame(rows,columns=['signal','code'])]).drop_duplicates()
    q = wide.merge(facts, on=['signal','date','code'], how='left', validate='one_to_one')
    q = q.merge(blocked.assign(blocked=True), on=['signal','code'], how='left', validate='many_to_one')
    q['banned'] = q.blocked.notna()
    ann = q.annual_published.fillna('9999').lt(q.signal)
    quarter = q.quarter_published.fillna('9999').lt(q.signal)
    apr, cash = q.annual_profit.where(ann), q.annual_cash.where(ann)
    latest = q.quarter_profit.where(quarter)
    q['reject'] = apr.le(0) | cash.le(0) | latest.le(0) | cash.lt(apr)
    q['passed'] = ~q.banned & apr.gt(0) & cash.ge(apr) & latest.gt(0)
    q['position'] = q.groupby('date').passed.cumsum()
    front = q[q.position.lt(40) | (q.position.eq(40) & q.passed)].copy()
    gaps = front[~(front.banned | front.reject | front.passed)]
    if len(gaps):
        gaps.to_csv(OUT/'unresolved.csv', index=False)
        raise ValueError(f'{len(gaps)} unresolved decisions inside selection boundary')
    front.to_csv(OUT/'eligibility.csv',index=False)
    selection = front[front.passed].copy()
    assert selection.date.nunique()==84 and selection.groupby('date').size().eq(40).all()
    return selection


def improvements(selection):
    evidence = pd.read_csv(INPUT/'comparison.csv')
    x = selection.merge(evidence, on=['date','code'], how='left', validate='one_to_one')
    assert (x.proof_published.lt(x.signal) & x.used_published.lt(x.signal)).all()
    assert (x.used.eq(x.annual_id) | x.used.eq(x.quarter_id)).all()
    # If the prior number is rounded, require an unambiguous sign.
    by_rate = x.rate.notna()
    x['improve'] = np.select([x.current.gt(x.prior_upper), x.current.le(x.prior_lower),
                              by_rate & x.rate.gt(0), by_rate & x.rate.lt(0)],
                             [1., 0., 1., 0.], default=np.nan)
    mergers = pd.read_csv(INPUT/'mergers.csv')
    changed = pd.MultiIndex.from_frame(x[['signal','code']]).isin(pd.MultiIndex.from_frame(mergers[['signal','code']]))
    x['eligible'] = x.comparable & x.improve.notna() & ~changed
    x['entry'] = x.position.le(30)
    x['base'] = x.position.le(20)
    x['yield_cf'] = x.annual_cash / (10000 * x['size'])
    return x[FIELDS].sort_values(['date','rank']).reset_index(drop=True)


def build():
    OUT.mkdir(exist_ok=True)
    wide = universe()
    wide.to_csv(OUT/'universe.csv.gz',index=False)
    print('宽池',len(wide),'个股票月',wide.date.nunique(),'个月',flush=True)
    selected = qualify(wide)
    got = improvements(selected)
    got.to_csv(OUT/'screen.csv',index=False)
    frozen = pd.read_csv(ROOT/'data/screen.csv').sort_values(['date','rank']).reset_index(drop=True)
    pd.testing.assert_frame_equal(got,frozen,check_dtype=False,rtol=1e-12,atol=1e-12)
    print('候选名单及字段核对通过',len(got),'可比',got.eligible.sum())
    return wide,got


if __name__ == '__main__':
    build()



