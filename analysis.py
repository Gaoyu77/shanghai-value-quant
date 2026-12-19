"""Reproduce report diagnostics with Python's standard library."""
from collections import defaultdict
from statistics import mean
import csv
import engine as e
from run import records, load_peers, OUT, MATCH


def factors():
    ic, groups = defaultdict(list), defaultdict(list)
    for row in records("ic.csv"):
        ic[row["factor"]].append(float(row["rank_ic"]))
    for row in records("quintiles.csv"):
        groups[row["factor"], int(row["quintile"])].append(float(row["return"]))
    for f in ic:
        assert len(ic[f]) == 72
        print(f, "Rank IC %.4f" % mean(ic[f]),
              "月均分组收益", " ".join(f"{mean(groups[f,i]):.2%}" for i in range(1,6)))


def attribution(nav, coefficients="coefficients.csv"):
    keys = ["截距","BP","SIZE","VOL","改善"]
    coeff = {(r["model"],r["date"]):r for r in records(coefficients)}
    expo = {(r["模型"],r["date"]):r for r in records("exposures.csv")}
    dates = list(nav)
    prev = {d:nav[p][0] for p,d in zip(dates,dates[1:])}
    out = defaultdict(lambda:defaultdict(float))
    for row in records("pnl.csv"):
        model, d = row["模型"], row["date"]
        k = model,d
        parts = {}
        for name in keys:
            parts[name] = prev[d]*float(expo[k][name] or 0)*float(coeff[k][name] or 0)
            assert abs(parts[name]-float(row[name] or 0)) < .0001
        for name in ["覆盖内残差","未覆盖股票","日内成交","佣金","冲击","产品费","回购利息","回购费"]:
            parts[name] = float(row[name])
        assert abs(sum(parts.values()) - (nav[d][0]-prev[d])) < .0001
        for name,value in parts.items():
            out[model][name] += value/e.CAPITAL*100
    with (OUT/"attribution.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        w = csv.writer(stream)
        w.writerow(["模型","项目","全期贡献百分点"])
        for model,parts in out.items():
            for name,val in parts.items():
                w.writerow([model,name,val])
            print(model,"全期贡献合计 %.4f 个百分点" % sum(parts.values()))


def capacity():
    limits = []
    for row in records("capacity.csv"):
        bound = min(float(row["当日成交额元"]),float(row["前20日均额元"]))*.05/.04
        limits.append(bound if row["当日可买"]=="True" else 0)
    for capital in (1e7,2e7):
        print(f"{capital/1e4:.0f} 万元新开仓单席覆盖 {sum(x>=capital for x in limits)}/{len(limits)}")


def windows():
    methods = {"研究策略": e.SHORT, "行业市值PB匹配": MATCH, "原月首排程": e.BASE}
    curves = {}
    by_window = defaultdict(dict)
    for row in records("windows.csv"):
        if row["执行"]!="五分钟":
            continue
        key, method = row["key"], methods[row["method"]]
        if (key,method) not in curves:
            curves[key,method] = e.account(key,method,25,.05,"分时")
        result = e.measure(curves[key,method],row["start"],row["end"])
        for i,col in enumerate(["total","cagr","mdd","sharpe"]):
            assert abs(result[i]-float(row[col])) < 1e-8,(key,method,col)
        by_window[key,row["window"]][method] = result
    for name in ("至截止日","固定一年","固定三年","固定五年"):
        for method in (e.BASE,MATCH):
            pairs = [(x[e.SHORT],x[method]) for (_,win),x in by_window.items() if win==name]
            better = sum(a[1]>b[1] and a[2]<=b[2]+1e-12 for a,b in pairs)
            print(name, "相对"+("月首对照" if method==e.BASE else method),f"同时达标 {better}/{len(pairs)}")
    return curves["202101",e.SHORT]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    e.load()
    load_peers()
    factors()
    capacity()
    attribution(windows())

