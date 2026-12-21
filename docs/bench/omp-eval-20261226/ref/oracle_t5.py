"""分単位の総当たりで参照実装を検算する (実装は独立: 瞬間を 1 分ずつ進める)。"""
import sys,random; sys.path.insert(0,"ref/t5"); import cronx
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
U=timezone.utc
def fires(items,both,n): return n.minute in M(items[0]) and n.hour in M(items[1]) and n.month in M(items[3]) and cronx.day_ok(n.date(),items,both)
def M(f): return set().union(*[i[1] for i in f])
def brute(e,after,days):
    items,both=cronx.parse(e); tz=after.tzinfo; u=after.astimezone(U).replace(second=0,microsecond=0)
    for _ in range(days*1440):
        prev=u.astimezone(tz); u+=timedelta(minutes=1); l=u.astimezone(tz); n=l.replace(tzinfo=None,fold=0); p=prev.replace(tzinfo=None,fold=0)
        hit=l.fold==0 and fires(items,both,n)
        x=p+timedelta(minutes=1)
        while x<n: hit=hit or fires(items,both,x); x+=timedelta(minutes=1)
        if hit: return l
    return None
rnd=random.Random(1); bad=0; N=0
zs=[("America/New_York",(2027,3,12)),("America/New_York",(2026,10,31)),("Australia/Lord_Howe",(2026,10,2)),("Australia/Lord_Howe",(2026,4,3)),("Africa/Cairo",(2026,4,22)),("Africa/Cairo",(2026,10,28))]
for _ in range(400):
    z,s=rnd.choice(zs); a=datetime(*s,tzinfo=ZoneInfo(z))+timedelta(minutes=rnd.randrange(4320))
    e=f"{rnd.choice(['*/20','0','30','15,45','*/7','50-10/5'])} {rnd.choice(['*','0','1','2','1-3','23-2','*/2'])} {rnd.choice(['*','L','LW','1W','*/2','1','25'])} * {rnd.choice(['*','SUN','SUN#1','SAT-MON','FRIL'])}"
    b=brute(e,a,20); r=cronx.next_run(e,a); N+=1
    if b is None: ok=r is None or r-a>timedelta(days=19)
    else: ok=r is not None and r.astimezone(U)==b.astimezone(U)
    if not ok: bad+=1; print(e,a,b,r)
print("checked",N,"bad",bad)
