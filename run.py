"""Offline replay of the report's main account and controls, Python 3.11+."""
from pathlib import Path
from datetime import date
import csv
import math
import statistics
import engine as e

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "research"
OUT = ROOT / "results"
MATCH = "行业市值PB匹配"


def records(name):
    opener = e.gzip.open if str(name).endswith(".gz") else open
    with opener(DATA / name, "rt", encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def load_peers(matched="matched.csv.gz"):
    for row in records(matched):
        key = row["start_year"], MATCH
        e.goals[key].setdefault(row["date"], {})[row["code"]] = float(row["target_weight"])
    for row in records("market_extra.csv.gz"):
        d, c, p, prev, amt, adv, buy, sell, st, gone = row.values()
        assert c not in e.prices[d]
        e.prices[d][c] = (float(p), float(prev), .05 * min(float(amt), float(adv)),
                          int(buy), int(sell), int(st), int(gone))
    for row in records("bars_extra.csv.gz"):
        d, c, b, px, amt, buy, sell = row.values()
        e.tape[d, c][int(b)] = float(px), float(amt), int(buy), int(sell)


def summary(values):
    dates = list(values)
    nav = list(values.values())
    r = [b/a-1 for a, b in zip(nav, nav[1:])]
    years = (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days / 365.2425
    peak = nav[0]
    mdd = 0.
    for v in nav:
        peak = max(peak, v)
        mdd = max(mdd, 1-v/peak)
    vol = statistics.stdev(r)*math.sqrt(252)
    return nav[-1]/nav[0]-1, (nav[-1]/nav[0])**(1/years)-1, vol, statistics.mean(r)*252/vol, mdd


def main(screen="screen.csv", matched="matched.csv.gz"):
    e.load(screen)
    load_peers(matched)
    OUT.mkdir(exist_ok=True)
    curves = {}
    for name, method in [("价值优选", e.SHORT), ("匹配基准", MATCH), ("月首对照", e.BASE)]:
        account = e.account("202101", method, 25, .05, "分时")
        curves[name] = {d: v[0]/e.CAPITAL for d, v in account.items()}
    ref = list(records("nav.csv"))
    curves["沪深300"] = {r["日期"]: float(r["沪深300价格指数"]) for r in ref}
    for label, col in zip(curves, ["五分钟研究策略","五分钟行业市值PB匹配","五分钟原月首排程"]):
        assert len(curves[label]) == len(ref) == 1439
        assert max(abs(curves[label][r["日期"]] - float(r[col])) for r in ref) < 1e-9, label
    with (OUT/"nav.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["日期", *curves])
        for d in curves["价值优选"]:
            w.writerow([d, *(v[d] for v in curves.values())])
    with (OUT/"metrics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["账户","累计收益","日历年化","年化波动","夏普","最大回撤"])
        for name, values in curves.items():
            row = summary(values)
            w.writerow([name, *row])
            print(f"{name}  年化 {row[1]:.4%}  最大回撤 {row[4]:.4%}  夏普 {row[3]:.3f}")
    print("通过逐日净值核对，结果保存在 results/。")


if __name__ == "__main__":
    main()
