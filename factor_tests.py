"""Ex-post tests. None of these outcomes are inputs to screening or execution."""
import numpy as np
import pandas as pd
from screening import OUT, INPUT, ROOT, returns


def style(g):
    x = pd.DataFrame({'BP':1/g.pb,'SIZE':np.log(g['size']),'VOL':g.vol})
    c = x.clip(x.quantile(.01),x.quantile(.99),axis=1)
    return x, (c-c.mean())/c.std(ddof=1)


def test_monthly(wide):
    marks = pd.read_csv(INPUT/'marks.csv.gz',index_col=0,float_precision='round_trip')
    outcome = marks.shift(-1).div(marks).sub(1)
    rows, groups = [], []
    for d, g in wide[wide.date<'2026'].groupby('date'):
        g = g.sort_values('code').set_index('code')
        raw,z = style(g)
        y = outcome.loc[d].reindex(g.index)
        assert np.isfinite(y).all()
        for f in raw:
            rows.append([g.signal.iloc[0],f,len(y),raw[f].corr(y),raw[f].rank().corr(y.rank())])
            bucket = pd.qcut(raw[f].rank(method='first'),5,labels=False)+1
            for q in range(1,6):
                v = y[bucket==q]
                groups.append([g.signal.iloc[0],f,q,v.mean(),len(v)])
    for name, values in [('ic',rows), ('quintiles',groups)]:
        ref = pd.read_csv(ROOT/'research'/f'{name}.csv')
        got = pd.DataFrame(values, columns=ref.columns)
        got.to_csv(OUT/f'{name}.csv',index=False)
        pd.testing.assert_frame_equal(got,ref,rtol=1e-7,atol=1e-9)
    print('72 期 IC 与五分组检验通过',flush=True)


def valuation():
    pieces = []
    for block,first,last in [('history','2021-01-01','2025-12-31'),('late','2026-01-01','2026-11-20')]:
        x = returns(block)
        fix = pd.read_csv(INPUT/f'{block}_valuation.csv.gz',float_precision='round_trip')
        values = x.to_numpy(copy=True)
        i,j = x.index.get_indexer(fix.day),x.columns.get_indexer(fix.code)
        assert i.min() >= 0 and j.min() >= 0 and np.isnan(values[i,j]).all()
        values[i,j] = fix['return']
        x = pd.DataFrame(values,index=x.index,columns=x.columns)
        pieces.append(x.loc[first:last])
    pieces.append(pd.read_csv(INPUT/'tail.csv.gz',index_col=0,float_precision='round_trip'))
    y = pd.concat(pieces)
    assert y.index.is_unique and len(y)==1438
    return y


def regress(wide,selected):
    y = valuation()
    eligible = selected[selected.eligible].set_index(['date','code']).improve
    rows = []
    for date, g in wide[wide.date>='2021'].groupby('date'):
        monthly = y.loc[y.index.str.startswith(date[:7])]
        g = g.set_index('code')
        imp = eligible.loc[date]
        for name,frame in [('沪市宽池风格',g), ('40池内盈利改善',g.loc[imp.index])]:
            _,z = style(frame)
            if name.startswith('40'):
                z['改善'] = imp-imp.mean()
            z.insert(0,'截距',1.)
            design = z.to_numpy()
            for day,v in zip(monthly.index,monthly.reindex(columns=z.index).to_numpy()):
                ok = np.isfinite(v)
                x,obs = design[ok],v[ok]
                b,_,rank,_ = np.linalg.lstsq(x,obs,rcond=None)
                assert rank == x.shape[1]
                r2 = 1 - np.sum((obs-x@b)**2)/np.sum((obs-obs.mean())**2)
                rows.append(dict(date=day,model=name,execution=date,eligible=len(v),
                                 n=len(obs),r2=r2,**dict(zip(z.columns,b))))
    ref = pd.read_csv(ROOT/'research/coefficients.csv')
    got = pd.DataFrame(rows).sort_values(['date','model'],ascending=[True,False]).reset_index(drop=True)
    got.to_csv(OUT/'coefficients.csv',index=False)
    keys=['date','model']
    pd.testing.assert_frame_equal(got.set_index(keys).sort_index(),ref.set_index(keys).sort_index(),
                                  rtol=1e-8,atol=1e-10)
    print('两组 2,876 个截面回归通过',flush=True)


if __name__ == '__main__':
    wide = pd.read_csv(OUT/'universe.csv.gz',float_precision='round_trip')
    selected = pd.read_csv(OUT/'screen.csv')
    test_monthly(wide)
    regress(wide,selected)

