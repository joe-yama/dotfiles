"""table.py — results/agentic_*.json を条件 × 課題で一覧にする。"""
import json,glob,os
EV=os.path.dirname(os.path.abspath(__file__))
for a in ("F","N","Fm","Nh","Nl","Gx","Gm","Gl","T","Tm"):
    for f in sorted(glob.glob(f"{EV}/results/agentic_{a}_r[12].json")):
        d=json.load(open(f)); tot=[0,0,0]
        print(f"## {a} r{d['round']} thinking={d['thinking']}")
        for k in sorted(d["tasks"]):
            v=d["tasks"][k]; h=v["hidden"]; o=v["original_tests"]; vi=v["visible"]
            # note 付き (F r1 の t5/t6 = 試走分) は bash_s にシェル 1 回 約 10 秒の余計な待ちを含むので足さない
            # G は自作の確認スクリプトの時間切れ待ち (60〜300 秒) が bash_s に入らないので実時間 (wall) を使う
            t=v["wall_s"] if v["rc"]=="timeout" or a[0]=="G" else round(v["model_s"]+(0 if v.get("note") else v["bash_s"]),1); tot[0]+=t; tot[1]+=v["output_tokens"]; tot[2]+=v["reasoning_tokens"]
            print(f"  {k:12} rc={v['rc']} 時間{t:7.1f}s (wall {v['wall_s']}) hidden {h['passed']}/{h['passed']+h['failed']} {h['failed_tests'] or ''} 自作込 {vi['passed']}/{vi['passed']+vi['failed']} 原本 {o['passed']}/{o['passed']+o['failed']} out {v['output_tokens']} 思考 {v['reasoning_tokens']} 上限到達 {v['length_stops']} ctx {v['max_context']} ja {v['final_ja_ratio']}")
        print(f"  計 {len(d['tasks'])} 課題 {tot[0]:.0f}s out {tot[1]} 思考 {tot[2]}")
