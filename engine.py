"""Python 3 标准库复算。默认核对 14 个半年起点，--all 加入其余 70 个月份。"""
from pathlib import Path
from datetime import date
from collections import defaultdict
import csv, gzip, math, statistics, sys
P = Path(__file__).resolve().parent / 'data'
BASE, CF, SECOND = '主策略', '现金流收益率', '次日换仓'
SHORT, LONG = '次日及前21至7留50%', '次日及节前'
LARGE, SMALL = '次日及前28至7留75%', '次日及前28至7留25%'
CAPITAL = 10_000_000.

def read(name):
    opener = gzip.open if str(name).endswith('.gz') else open
    with opener(P/name,'rt',encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f)
        next(rows)
        yield from rows

"""从每月的 40 只筛选记录重建目标名单，不依赖 pandas 或排序文件。"""
def rebuild(screen='screen.csv'):
    groups=defaultdict(lambda:defaultdict(list))
    for code,d,signal,rank,base,tiny,valid,pb,imp,entry,cash in read(screen):
        assert signal<d
        groups[d][tiny=='True'].append((code,int(rank),base=='True',valid=='True',
                          float(pb or 0),float(imp or 0),entry=='True',float(cash or 0)))
    def ranked(items):
        # PB 越低分数越高。同值取平均名次，再以原始排序和股票代码破同分。
        pb=[i[4] for i in items]
        def order(a):
            rank=1+sum(x<a[4] for x in pb)+(pb.count(a[4])-1)/2
            value=(len(pb)-rank)/max(len(pb)-1,1)
            return (-value-a[5],a[1],a[0])
        return sorted(items,key=order)
    queues={}
    for d,g in sorted(groups.items()):
        assert sum(map(len,g.values()))==40
        queues[d]=[]
        for small,items in sorted(g.items()):
            n=sum(i[2] for i in items)
            if not n:continue
            fixed=[i[0] for i in items if i[2] and not i[3]]
            valid=[i for i in items if i[3]]
            keep=[i[0] for i in ranked(valid) if i[5]==1]
            fresh=[i[0] for i in ranked([a for a in valid if a[6]])]
            cash=[i[0] for i in sorted(valid,key=lambda a:(-a[7],a[1],a[0]))]
            queues[d].append((small,n,fixed,keep,fresh,cash))
    result=defaultdict(dict)
    dates=list(queues)
    for i,d0 in enumerate(dates):
        for strategy in [BASE,CF]:
            old=set()
            for d in dates[i:]:
                weights={}
                for small,n,fixed,keep,fresh,cash in queues[d]:
                    if strategy==CF:keep,fresh=cash[:(3*n+1)//2],cash
                    held=[code for code in keep if code in old][:n-len(fixed)]
                    selected=(fixed+held+[code for code in fresh if code not in held])[:n]
                    weights.update({c:min(.04,.16/n) if small else .04 for c in selected})
                assert len(weights)==20 and sum(weights.values())<=.80000001
                result[d0[:7].replace('-',''),strategy][d]=weights
                old=set(weights)
    checked=0
    for key,d,c,w,_,strategy in read('targets.csv.gz'):
        if abs(result[key,strategy][d][c]-float(w))>1e-12:
            raise ValueError((key,d,c,w,strategy))
        checked+=1
    assert checked==sum(len(x) for v in result.values() for x in v.values())==142800
    print('从 40 只候选重建并核对',checked,'条目标',flush=True)
    return result


def load(screen='screen.csv'):
    global days, cal, goals, prices, tape
    cal={r[0]:tuple(map(float,r[1:])) for r in read('calendar.csv')}
    days=list(cal)
    goals=rebuild(screen)
    prices=defaultdict(dict)
    for d,c,p,prior,amt,adv,buy,sell,st,gone in read('market.csv.gz'):
        prices[d][c]=(float(p),float(prior),min(float(amt),float(adv))*.05,int(buy),int(sell),int(st),int(gone))
    tape=defaultdict(dict)
    for d,c,b,p,a,buy,sell in read('bars.csv.gz'):
        tape[d,c][int(b)]=(float(p),float(a),int(buy),int(sell))

def appointments(k,label):
    origin=goals[k,label if label in (CF,'行业市值PB匹配') else BASE]
    # 只覆盖 2024 年春节的目标，其余年份照旧。
    mapping={'21改28':(SHORT,SMALL),'28改21':(SMALL,SHORT),'21取消':(SHORT,SECOND),'28取消':(SMALL,SECOND)}
    if label=='行业市值PB匹配':label=SHORT
    normal,check24=mapping.get(label,(label,label))
    lag=int(normal in (SECOND,SHORT,LONG,LARGE,SMALL))
    rules={SHORT:(21,.5),LONG:(28,.5),LARGE:(28,.75),SMALL:(28,.25)}
    actions={days[days.index(d)+lag]:q for d,q in origin.items()}
    start=days.index(min(origin))
    old={}; scale=None; resets={}; blocked=set()
    for d in days[start:]:
        if d in origin:blocked.clear()
        length,keep=rules.get(check24 if d.startswith('2024-') else normal,(0,1.))
        ratio=keep if 7<cal[d][4]<=length else 1.
        if d in actions or scale!=ratio:
            if d in actions:old=actions[d]
            scale=ratio
            resets[d]={c:w*scale for c,w in old.items() if c not in blocked}
        blocked.update(c for c,x in prices[d].items() if x[5])
    return start,resets

def account(k,label,bp,rate,mode):
    start,actions=appointments(k,label)
    cash=nav=CAPITAL
    cost=.001+bp/10000
    due=0.
    qty=defaultdict(float); pending={}
    curve={days[start-1]:(nav,0.,0.,0.)}
    for d in days[start:]:
        p=prices[d]
        fee,low,n,cap,_=cal[d]
        product=nav*fee; received=due
        cash+=received-product
        principal=0.
        if d not in actions and not pending and d!=days[-1]:
            principal=1e5*math.floor(min(max(0.,cash)/1.00001,cap)/1e5)
        due=principal*low*n/36500
        repo_fee=principal*.00001
        cash-=repo_fee
        for c in list(qty):
            if p[c][6]:qty.pop(c); pending.pop(c,None)
        if d in actions:
            pre=nav+received-product if rate else cash+sum(x*p[c][0] for c,x in qty.items())
            w=actions[d]; session=0
            pending={c:-v for c,v in qty.items()}
            for c,x in w.items():
                pending[c]=x*pre/p[c][int(rate>0)]-qty.get(c,0.)
            initial=pending.copy()
        for c,v in list(pending.items()):
            if (v>0 and p[c][5]) or v==0:del pending[c]
        spent=defaultdict(float); gross=0.
        for b in (range(1,47) if rate else (0,)):
            if not pending:break
            requests=[]; buys=sells=0.
            for c in sorted(pending):
                v=pending[c]
                px,_,limit,canbuy,cansell,_,_=p[c]
                if rate:
                    part=tape.get((d,c),{}).get(b)
                    if part is None:continue
                    px,amount,canbuy,cansell=part
                    limit=min(amount*rate,max(0.,limit-spent[c]))
                    if session==0 and mode in ('午后13','午后14'):
                        if b<(int(mode[-2:])-11)*12:continue
                    elif session==0:
                        allowance=abs(initial[c])*(b//6+1)/8
                        v=math.copysign(max(0.,allowance-abs(initial[c]-v)),v)
                if not (canbuy if v>0 else cansell):continue
                value=math.copysign(min(abs(v)*px,limit),v)
                if not value:continue
                if value>0:buys+=value
                else:sells-=value
                requests.append((c,value,px))
            available=cash if rate else cash+sells*(1-cost)
            factor=min(1.,max(0.,available)/(buys*(1+cost))) if buys else 1.
            gross+=sells+buys*factor
            cash+=sells*(1-cost)-buys*factor*(1+cost)
            for c,val,px in requests:
                if val>0:val*=factor
                change=val/px
                qty[c]=max(0.,qty[c]+change)
                spent[c]+=abs(val)
                pending[c]-=change
                if abs(pending[c])*px<.01:del pending[c]
        pending={c:v for c,v in pending.items() if abs(v)*p[c][0]>=.01}
        qty=defaultdict(float,{c:v for c,v in qty.items() if v>1e-8})
        nav=cash+sum(v*p[c][0] for c,v in qty.items())
        curve[d]=(nav,gross*cost,received-repo_fee,repo_fee)
        session+=1
    return curve

def measure(curve,first,last):
    dates=[d for d in curve if d<=last]
    assert dates[0]==first and dates[-1]==last
    nav=[curve[d][0] for d in dates]
    nav[-1]+=curve[last][3]
    years=(date.fromisoformat(last)-date.fromisoformat(first)).days/365.2425
    r=[b/a-1 for a,b in zip(nav,nav[1:])]
    high=nav[0]; dd=0.
    for a in nav:
        high=max(high,a); dd=max(dd,1-a/high)
    return [nav[-1]/CAPITAL-1,(nav[-1]/CAPITAL)**(1/years)-1,dd,
            statistics.mean(r)*math.sqrt(252)/statistics.stdev(r),nav[-1],
            sum(curve[d][1] for d in dates),sum(curve[d][2] for d in dates)+curve[last][3]]

def check_ends(curve,expected):
    # 提前终止时撤销当天新开回购的手续费，不改变随后正常运行的净值。
    peak=CAPITAL;dd=0.;first=date.fromisoformat(next(iter(curve)))
    n=0
    for d,(nav,_,_,repo_fee) in curve.items():
        if d in expected:
            end=nav+repo_fee
            annual=(end/CAPITAL)**(365.2425/(date.fromisoformat(d)-first).days)-1
            draw=max(dd,1.-end/peak)
            x,y=expected[d]
            if max(abs(annual-x),abs(draw-y))>1e-8:raise ValueError((d,annual,x,draw,y))
            n+=1
        peak=max(peak,nav);dd=max(dd,1.-nav/peak)
    assert n==len(expected)
    return n

def run():
    load()
    tasks=defaultdict(list)
    for r in read('expected.csv'):
        if '--all' in sys.argv or r[1][-2:] in ['01','07']:tasks[tuple(r[:5])].append(r[5:])
    results=[]; worst=[0.]*7
    ends=defaultdict(dict);count=0
    for mode,key,d,ro,rn,do,dn in read('expected_ends.csv.gz'):
        ends[mode,key,BASE][d]=(float(ro),float(do))
        ends[mode,key,SHORT][d]=(float(rn),float(dn))
    for i,(key,refs) in enumerate(tasks.items()):
        mode,k,method,bp,rate=key
        curve=account(k,method,int(bp),float(rate),mode)
        if bp=='25' and float(rate) in [0,.05] and (mode,k,method) in ends:
            count+=check_ends(curve,ends[mode,k,method])
        for window,start,end,*expected in refs:
            got=measure(curve,start,end)
            err=[abs(x-float(y)) for x,y in zip(got,expected)]
            worst=[max(a,b) for a,b in zip(err,worst)]
            if max(err[:4])>1e-8 or max(err[4:])>.01:raise ValueError((key,window,err))
            results.append([*key,window,start,end,*got])
            if k=='202101' and method in [BASE,SHORT] and window=='至截止日' and bp=='25' and float(rate) in [0,.05]:
                print(mode,method,'年化 %.4f%%，回撤 %.4f%%'%(got[1]*100,got[2]*100),flush=True)
        if i%100==99:print('已复算',i+1,'个账户',flush=True)
    with open(P.parent/'replayed.csv','w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow('mode key method bp rate window start end total cagr mdd sharpe end_equity cost repo_net'.split())
        writer.writerows(results)
    assert count==18288
    print('另核对 2026 年',count//2,'个截账配对')
    print('通过',len(tasks),'个账户，',len(results),'个窗口。终值最大误差 %.8f 元'%worst[4])
if __name__=='__main__':run()
