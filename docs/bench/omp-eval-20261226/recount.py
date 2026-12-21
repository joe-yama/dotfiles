"""recount.py <jsonl> — 全 agent_end を通算してモデル時間・トークンを数え直す。"""
import json,re,sys
def recount(f):
    ms=[];bash=0;n=0
    for l in open(f):
        try: d=json.loads(l)
        except Exception: continue
        if d.get("type")=="agent_end": ms+=d["messages"]
        if d.get("type")=="tool_execution_end":
            w=re.search(r'"wallTimeMs":\s*([0-9.]+)',json.dumps(d)); bash+=float(w[1])/1000 if w else 0; n+=bool(w)
    a=[m for m in ms if m["role"]=="assistant"]; u=[m.get("usage") or {} for m in a]
    return {"assistant_msgs":len(a),"tool_calls":sum(c.get("type")=="toolCall" for m in a for c in m["content"]),"output_tokens":sum(x.get("output",0) for x in u),
      "reasoning_tokens":sum(x.get("reasoningTokens") or 0 for x in u),"model_s":round(sum(m.get("duration") or 0 for m in a)/1000,1),"bash_s":round(bash,1),"bash_calls":n,
      "length_stops":sum(m.get("stopReason")=="length" for m in a),"sum_ttft_s":round(sum(m.get("ttft") or 0 for m in a)/1000,1),
      "max_context":max((x.get("input",0) or 0)+(x.get("cacheRead",0) or 0) for x in u)}
if __name__=="__main__":
    for f in sys.argv[1:]: print(f.split("/runs/")[-1],recount(f))
