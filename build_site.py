"""从 run.py 或 pipeline.py 的正式日净值生成网页数据。仅依赖 Python 标准库。"""
import csv
import json
import math
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SITE = ROOT / "docs"


def read_csv(name):
    with (ROOT / "results" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))[1:]


def period_returns(rows, prefix):
    # 保留每个自然月或自然年最后一个交易日。首行为 2020 年末起始净值。
    closes = {}
    for row in rows:
        closes[row[0][:prefix]] = row
    endpoints = list(closes.values())
    return [(end[0], end[1] / start[1] - 1, end[4] / start[4] - 1)
            for start, end in zip(endpoints, endpoints[1:])]


def main():
    nav = [[date, *map(float, values)] for date, *values in read_csv("nav.csv")]
    dates = [row[0] for row in nav]
    assert len(nav) == 1439 and dates == sorted(set(dates))
    assert (dates[0], dates[-1]) == ("2020-12-31", "2026-12-09")
    months = period_returns(nav, 7)
    years = period_returns(nav, 4)
    assert len(months) == 72 and len(years) == 6
    for i, year in enumerate(years):
        for col in (1, 2):
            compounded = math.prod(1 + row[col] for row in months[i*12:(i+1)*12]) - 1
            assert math.isclose(compounded, year[col], abs_tol=1e-12)

    # 12 月仅观察到 9 日，保留该格，排除在完整月份的计数之外。
    complete = months[:-1]
    assert sum(a > 0 for _, a, b in complete) == 46
    assert sum(a > b for _, a, b in complete) == 48
    _, total, annual, vol, sharpe, drawdown = read_csv("metrics.csv")[0]
    stats = [float(v) for v in [total, annual, vol, drawdown, sharpe, nav[-1][1]]]
    assert math.isclose(stats[0], nav[-1][1] - 1, abs_tol=1e-12)
    data = dict(nav=nav, years=[[d[:4], a, b] for d, a, b in years],
                months=[[a, b] for _, a, b in months], six=stats)
    with (SITE / "data.js").open("w", encoding="utf-8") as f:
        for name, values in data.items():
            f.write(f"const {name} = {json.dumps(values, allow_nan=False)};\n")
    with (SITE / "monthly.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["月份", "价值优选", "沪深300", "收益差", "期末交易日"])
        for date, a, b in months:
            writer.writerow([date[:7], a, b, a-b, date])
    shutil.copyfile(ROOT / "results/nav.csv", SITE / "nav.csv")
    print("已核对 1,439 个净值点、72 个月份和 6 个年度。")


if __name__ == "__main__":
    main()
