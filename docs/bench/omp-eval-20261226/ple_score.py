"""ple_score.py — n-gram 表の精度だけを変えた 2 パックを、同じ文脈の「次の 1 トークン」の分布で比べる。
  build <base>                 コーパスを作る (日本語文書 / コード / 英語文書 / エージェント記録、各 80 窓)
  run <base> <model> <out> [n] 各窓を greedy 1 トークン・logprobs 1024 で採点
  cmp <基準> <比較>             基準 (BF16 表) から見た KL・top-1 一致と、実際の次トークンの NLL の対比較
本体の重みは同じなので、差は表の量子化だけで生じる。"""
import glob, json, math, os, random, subprocess, sys, time, urllib.request
EV=os.path.dirname(os.path.abspath(__file__)); C=f"{EV}/results/ple_corpus.json"
def post(base,path,body):
    r=urllib.request.Request(base+path,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=300))
def build(base):
    rnd=random.Random(20261226); M=json.load(urllib.request.urlopen(base+"/v1/models"))["data"][0]["id"]
    ja="\n".join(open(f).read() for f in sorted(glob.glob("/Users/joe/dotfiles/docs/*.md")))
    lib=os.path.dirname(os.__file__); code="\n".join(open(f"{lib}/{n}.py").read() for n in ("argparse","heapq","dataclasses","sched","shlex","textwrap","csv","statistics"))
    en=subprocess.run("man zshall | col -bx",shell=True,capture_output=True,text=True).stdout
    ag=[]
    for f in sorted(glob.glob(f"{EV}/runs/G[xm]_r1/*.jsonl")):
        for l in open(f,errors="replace"):
            if l.startswith('{"type":"message_end"'):
                for c in json.loads(l)["message"].get("content") or []:
                    if isinstance(c,dict) and c.get("type") in ("text","thinking"): ag.append(c.get("text") or c.get("thinking") or "")
    out=[]
    for s,t,w in (("ja",ja,1100),("code",code,1900),("en",en,2200),("agent","\n".join(ag),1900)):
        for _ in range(80):
            a=rnd.randrange(0,len(t)-w); ids=post(base,"/tokenize",{"model":M,"content":t[a:a+w],"add_special":False})["tokens"]
            n=min(len(ids)-4,rnd.randrange(250,600)); nxt=post(base,"/detokenize",{"model":M,"tokens":[ids[n]]})
            out.append({"s":s,"ids":ids[:n],"next":nxt.get("content",nxt.get("text"))})
    json.dump(out,open(C,"w"),ensure_ascii=False); print(len(out),"窓",sum(len(x["ids"]) for x in out),"トークン")
def run(base,model,out,n=None):
    W=json.load(open(C)); W=W if n is None else W[::len(W)//int(n)][:int(n)]; t0=time.time(); res=[]
    for w in W:
        r=post(base,"/v1/completions",{"model":model,"prompt":w["ids"],"max_tokens":1,"temperature":0,"logprobs":1024})
        assert r["usage"]["prompt_tokens"]==len(w["ids"]); assert not (r["usage"].get("prompt_tokens_details") or {}).get("cached_tokens")
        res.append({"s":w["s"],"next":w["next"],"n":len(w["ids"]),"top":r["choices"][0]["logprobs"]["top_logprobs"][0]})
    json.dump(res,open(out,"w"),ensure_ascii=False); print(len(res),"窓",round(time.time()-t0),"s")
def cmp(A,B):
    a,b=json.load(open(A)),json.load(open(B)); assert len(a)==len(b); rows=[]
    for x,y in zip(a,b):
        P,Q=x["top"],y["top"]; fl=min(Q.values()); kl=sum(math.exp(p)*(p-Q.get(k,fl)) for k,p in P.items())
        g=lambda d: -d.get(x["next"],min(d.values()))
        rows.append((x["s"],kl,max(P,key=P.get)==max(Q,key=Q.get),g(P),g(Q)))
    rnd=random.Random(1)
    for s in ("ja","code","en","agent",None):
        r=[x for x in rows if s in (None,x[0])]; k=sorted(x[1] for x in r); d=[x[4]-x[3] for x in r]; m=lambda v:sum(v)/len(v)
        bs=sorted(m([d[rnd.randrange(len(d))] for _ in d]) for _ in range(2000))
        print(f"{s or '全体':6} n={len(r):3} top-1 一致 {100*m([x[2] for x in r]):5.1f}% KL 中央値 {k[len(k)//2]:.4f} 平均 {m(k):.4f} | NLL 基準 {m([x[3] for x in r]):.3f} 比較 {m([x[4] for x in r]):.3f} 差 {m(d):+.4f} [95% {bs[50]:+.4f}, {bs[1949]:+.4f}]")
globals()[sys.argv[1]](*sys.argv[2:])
