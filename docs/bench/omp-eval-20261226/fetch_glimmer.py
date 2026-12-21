"""Glimmer 1.5 無検閲版 (Shiftedx)、公式の下書きモデル、Splash 1.9.2 を取得し SHA-256 を照合する。中断しても続きから。"""
import hashlib, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
MD=os.path.expanduser("~/.mlx-serve/models"); EV=os.path.dirname(os.path.abspath(__file__))
R={"Shiftedx/Muse-Glimmer-1.5-30B-Abliterated-QAD-INT4-Vision-MLX":"7305f709ec11e549b80c086527810ee441d21a78",
   "meta-models/Muse-Glimmer-1.5-30B-assistant":"f8417c127ef82fd30337acd210ea2a89c9f9f65c"}
STEP=128<<20; jobs=[]; fin=[]; want={}
def op(u,h={},t=60): return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=t)
for repo,rev in R.items():
    d=f"{MD}/{repo}"; os.makedirs(d,exist_ok=True)
    for s in json.load(op(f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"))["siblings"]:
        n,size,f=s["rfilename"],s["size"],f"{d}/{s['rfilename']}"; u=f"https://huggingface.co/{repo}/resolve/{rev}/{n}"
        if s.get("lfs"): want[f]=s["lfs"]["sha256"]
        if os.path.exists(f) and os.path.getsize(f)==size: continue
        if size<8<<20: open(f,"wb").write(op(u).read()); continue
        fd=os.open(f+".partial",os.O_RDWR|os.O_CREAT,0o644); fin.append((f,fd,size))
        jobs+=[(u,fd,a,min(a+STEP,size)) for a in range(0,size,STEP)]
T=f"{EV}/splash-dl/splash-1.9.2-arm64-macos26.tar.gz"; want[T]="1fd96f5e4d5b213935544f7e42aefe32bd24be57c0cc1a780292638e532b419c"
if not os.path.exists(T): open(T,"wb").write(op("https://github.com/incoai/splash/releases/download/1.9.2/splash-1.9.2-arm64-macos26.tar.gz",t=300).read())
print("Splash 取得済",flush=True)
def get(j):
    u,fd,a,b=j
    for t in range(6):
        try:
            r=op(u,{"Range":f"bytes={a}-{b-1}"}); assert r.status==206; pos=a
            while pos<b:
                c=r.read(1<<20)
                if not c: raise IOError("short")
                os.pwrite(fd,c,pos); pos+=len(c)
            return
        except Exception as e: err=e; time.sleep(2*(t+1))
    raise RuntimeError((u,a,err))
t0=time.time(); print(f"取得 {sum(j[3]-j[2] for j in jobs)/1e9:.1f} GB",flush=True)
with ThreadPoolExecutor(8) as ex: list(ex.map(get,jobs))
for f,fd,size in fin: os.close(fd); assert os.path.getsize(f+".partial")==size; os.rename(f+".partial",f)
print(f"取得完了 {time.time()-t0:.0f}s",flush=True)
def h(f):
    with open(f,"rb") as x: return f,hashlib.file_digest(x,"sha256").hexdigest()==want[f]
with ThreadPoolExecutor(4) as ex: res=dict(ex.map(h,want))
for f,ok in res.items(): print("OK" if ok else "NG",f)
print("SHA-256 全一致" if all(res.values()) else "不一致あり"); sys.exit(0 if all(res.values()) else 1)
