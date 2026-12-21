"""参照実装 (日付単位で走査)。"""
import calendar, re
from datetime import datetime, timedelta, timezone, date
MON={n:i+1 for i,n in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DOW={n:i for i,n in enumerate("SUN MON TUE WED THU FRI SAT".split())}
F=[("minute",0,59,{}),("hour",0,23,{}),("dom",1,31,{}),("month",1,12,MON),("dow",0,7,DOW)]
def num(s,lo,hi,names):
    s=s.upper()
    if s in names: return names[s]
    if not re.fullmatch(r"[0-9]+",s): raise ValueError(s)
    v=int(s)
    if not lo<=v<=hi: raise ValueError(s)
    return v
def item(tok,f):
    name,lo,hi,names=f; T=tok.upper()
    if name=="dom":
        if T=="L": return ("L",0)
        if T=="LW": return ("LW",)
        if m:=re.fullmatch(r"L-([0-9]+)",T):
            n=int(m[1])
            if not 1<=n<=30: raise ValueError(tok)
            return ("L",n)
        if m:=re.fullmatch(r"([0-9]+)W",T): return ("W",num(m[1],lo,hi,{}))
    if name=="dow":
        if m:=re.fullmatch(r"([0-9A-Z]+)#([0-9]+)",T):
            k=int(m[2])
            if not 1<=k<=5: raise ValueError(tok)
            return ("#",num(m[1],lo,hi,names)%7,k)
        if m:=re.fullmatch(r"([0-9A-Z]+)L",T): return ("dL",num(m[1],lo,hi,names)%7)
    top=6 if name=="dow" else hi
    base,sl,st=tok.partition("/")
    step=1
    if sl:
        if not re.fullmatch(r"[0-9]+",st) or int(st)<1: raise ValueError(tok)
        step=int(st)
    if base=="*": vals=list(range(lo,top+1))
    elif "-" in base:
        a,b=base.split("-",1); a=num(a,lo,hi,names); b=num(b,lo,hi,names)
        if a<=b: vals=list(range(a,b+1))
        elif name=="dom": raise ValueError(tok)
        else:
            if name=="dow" and a==7: a=0; vals=list(range(a,b+1))
            else: vals=list(range(a,top+1))+list(range(lo,b+1))
        if name=="dow": vals=[v%7 for v in vals]
    else:
        a=num(base,lo,hi,names)
        if name=="dow": a%=7
        vals=list(range(a,top+1)) if sl else [a]
    return ("V",frozenset(vals[::step]))
def parse(e):
    p=e.split()
    if len(p)!=5: raise ValueError(e)
    return [[item(t,f) for t in x.split(",")] for x,f in zip(p,F)],p[2].startswith("*") or p[4].startswith("*")
def day_ok(d,items,both):
    last=calendar.monthrange(d.year,d.month)[1]; w=d.isoweekday()%7
    def dom(i):
        if i[0]=="V": return d.day in i[1]
        if i[0]=="L": return d.day==last-i[1]
        if i[0]=="LW":
            x=date(d.year,d.month,last)
            while x.isoweekday()>5: x-=timedelta(1)
            return d==x
        n=i[1]
        if n>last: return False
        x=date(d.year,d.month,n); k=x.isoweekday()
        if k==6: x=x+timedelta(2) if n==1 else x-timedelta(1)
        elif k==7: x=x-timedelta(2) if n==last else x+timedelta(1)
        return d==x
    def dow(i):
        if i[0]=="V": return w in i[1]
        if w!=i[1]: return False
        return (d.day-1)//7+1==i[2] if i[0]=="#" else d.day+7>last
    A=any(map(dom,items[2])); B=any(map(dow,items[4]))
    return (A and B) if both else (A or B)
def resolve(naive,tz):
    """壁時計 -> 発火する瞬間 (tz 付き)"""
    x=naive.replace(tzinfo=tz,fold=0)
    back=x.astimezone(timezone.utc).astimezone(tz)
    if back.replace(tzinfo=None,fold=0)==naive: return x
    # 飛ばされた時刻: 隙間の終わりを 1 分ずつ探す
    y=naive
    while True:
        y+=timedelta(minutes=1); x=y.replace(tzinfo=tz,fold=0)
        if x.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None,fold=0)==y: return x
def next_run(expr,after):
    items,both=parse(expr)
    if after.tzinfo is None or after.utcoffset() is None: raise ValueError("naive")
    tz=after.tzinfo; au=after.astimezone(timezone.utc)
    mins=sorted(set().union(*[i[1] for i in items[0]])); hrs=sorted(set().union(*[i[1] for i in items[1]])); mons=set().union(*[i[1] for i in items[3]])
    d=after.date()-timedelta(1)
    try: end=after.replace(year=after.year+10)
    except ValueError: end=after.replace(year=after.year+10,day=28)
    while d<=end.date():
        if d.month in mons and day_ok(d,items,both):
            best=None
            for h in hrs:
                for m in mins:
                    r=resolve(datetime(d.year,d.month,d.day,h,m),tz)
                    if r.astimezone(timezone.utc)>au and (best is None or r.astimezone(timezone.utc)<best.astimezone(timezone.utc)): best=r
            if best is not None: return best if best.astimezone(timezone.utc)<=end.astimezone(timezone.utc) else None
        d+=timedelta(1)
    return None
