import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
import engine as e
from run import DATA

def assignment(a,b):
    gap=lambda k: np.abs(np.log(a[k].to_numpy()[:,None]/b[k].to_numpy()[None,:]))
    v,p=gap('size'),gap('pb')
    sector=a.sector.to_numpy()[:,None]!=b.sector.to_numpy()[None,:]
    lim=np.log(1.25)
    excess=np.rint(100*(np.maximum(v-lim,0)+np.maximum(p-lim,0))).astype(int)
    # Mixed radix so one unit of any priority dominates the entire lower-priority assignment.
    n=len(a)
    cost=sector.astype(np.int64)
    for term, maximum in [((v>lim)|(p>lim),1),(excess,excess.max()),(~b.old.to_numpy(),1),(b.pb.rank(method='min').to_numpy(dtype=int),len(b))]:
        cost=cost*(n*maximum+1)+term
    i,j=linear_sum_assignment(cost)
    return b.iloc[j].reset_index(drop=True)

def main(pools=None, screen="screen.csv"):
    if pools is None:
        pools = pd.read_csv(DATA/"peers.csv")
    output = []
    ref = pd.read_csv(DATA/"matched.csv.gz",dtype={"start_year":str})
    goals = e.rebuild(screen)
    total = 0
    months = {d:g.sort_values(["rank","code"]) for d,g in pools.groupby("date")}
    for key,history in ref.groupby("start_year"):
        old = set()
        for d,expected in history.groupby("date"):
            g = months[d].assign(old=months[d].code.isin(old))
            weights = goals[key,e.BASE][d]
            chosen = g[g.code.isin(weights)]
            result = {}
            for (tiny,fixed),a in chosen.groupby(["tiny","fixed"]):
                b = a if fixed else assignment(a,g[(g.tiny==tiny)&g.eligible&(g.entry|g.old)])
                for src,dst in zip(a.code,b.code):
                    result[dst] = weights[src]
            assert len(result)==len(expected)==20
            assert all(abs(result[r.code]-r.target_weight)<1e-12 for r in expected.itertuples())
            output.extend((key,d,c,w) for c,w in result.items())
            old = set(result)
            total += len(old)
    assert total==12600
    print("行业、市值与 PB 逐席匹配通过", total)
    return pd.DataFrame(output,columns=["start_year","date","code","target_weight"])


if __name__=="__main__":
    main()

