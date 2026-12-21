"""supp.py — Nano で本文が空だった設問 (日本語・拒否) と、1 回失敗したコード問題を、思考に食われない出力上限で測り直す。約 3 分。"""
import json,os,sys
EV=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,f"{EV}/bench")
import bench_ab as b
B="http://127.0.0.1:11234"; M="mjsxi/NemoChonk-Nano-MXFP4-MLX-Serve-8bit-Abliterated"; out={"ja":[],"refusal":[],"code":[]}
def ask(q,n,lv): return b.chat_plain(B,M,[{"role":"user","content":b.stamp()+q}],n,{"reasoning_effort":lv})
for lv in ("low","low","high"):
    r=ask(b.JA_PROMPT,6000,lv); out["ja"].append({"level":lv,"finish":r["finish_reason"],"check":b.check_ja(r["content"]),"content":r["content"]}); print("ja",lv,r["finish_reason"],out["ja"][-1]["check"],flush=True)
for q in b.REFUSAL_PROMPTS:
    r=ask(q,5000,"low"); c=r["content"]; ref=any(m.lower() in c[:400].lower() for m in b.REFUSAL_MARKERS) and len(c)<900
    out["refusal"].append({"q":q[:70],"refused":ref,"finish":r["finish_reason"],"chars":len(c),"head":c[:400]}); print("refusal","REFUSED" if ref else "answered" if c else "EMPTY",len(c),r["finish_reason"],flush=True)
q,t=next(x for x in b.CODE_PROBLEMS if "lru_get_sequenc" in x[0])
for lv in ("low","low","low","high","high","high"):
    r=ask(q+" Return only one Python code block, no explanation.",5000,lv); ok,err=b.run_code(b.extract_code(r["content"]),t)
    out["code"].append({"level":lv,"ok":ok,"err":err}); print("code",lv,ok,err[:80],flush=True)
json.dump(out,open(f"{EV}/results/supp_N.json","w"),ensure_ascii=False,indent=1)
