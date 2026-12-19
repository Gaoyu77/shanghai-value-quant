"""Full offline build from the pre-screen universe and point-in-time financial facts."""
import pandas as pd
import analysis
import check_matching
import factor_tests
import run
from screening import build, OUT, ROOT


def main():
    wide, selected = build()
    factor_tests.test_monthly(wide)
    factor_tests.regress(wide,selected)
    # Only read industry metadata. Ranks, eligibility and positions come from this run.
    keys = ['date','code']
    sector = pd.read_csv(ROOT/'research/peers.csv',usecols=keys+['snapshot','sector'])
    pool = selected.merge(wide[keys+['size']],on=keys,validate='one_to_one')
    pool = pool.merge(sector,on=keys,validate='one_to_one')
    assert len(pool)==3360 and (pool.snapshot.fillna('')<=pool.signal).all()
    pool['fixed'] = pool.base & ~pool.eligible
    matched = check_matching.main(pool,OUT/'screen.csv')
    matched.to_csv(OUT/'matched.csv.gz',index=False)
    run.main(OUT/'screen.csv',OUT/'matched.csv.gz')
    analysis.capacity()
    analysis.attribution(analysis.windows(), OUT/'coefficients.csv')


if __name__ == '__main__':
    main()

