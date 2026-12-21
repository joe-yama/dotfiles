"""4bit 表 (現行) を逆量子化した行と BF16 表の行を 2 万行ぬき取りで比べる。同じ表なら相関はほぼ 1、行がずれていればほぼ 0。"""
import json, os, sys, numpy as np
MD=os.path.expanduser("~/.mlx-serve/models/")
def st(f):
    m=np.memmap(f,dtype=np.uint8,mode="r"); n=int(m[:8].view(np.uint64)[0]); h=json.loads(bytes(m[8:8+n])); return m,8+n,h
def bf(u): return (u.astype(np.uint32)<<16).view(np.float32)
q,qo,qh=st(MD+"AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw/ngram_table.bin")
b,bo,bh=st(MD+"local-eval/Qwen3.8-Flash-Next-Uncensored-iQ-4.7bpw-PLE16/"+(sys.argv[1] if len(sys.argv)>1 else "ngram_table.bin"))
for h in (qh,bh): print({k:(v if k=="__metadata__" else (v["dtype"],v["shape"])) for k,v in h.items()})
def arr(m,o,h,k,dt): v=h[k]; a,z=v["data_offsets"]; return m[o+a:o+z].view(dt).reshape(v["shape"])
K=[k for k in qh if k!="__metadata__"]; w=arr(q,qo,qh,next(k for k in K if k.endswith("weight")),np.uint32)
sc=arr(q,qo,qh,next(k for k in K if k.endswith("scales")),np.uint16); bi=arr(q,qo,qh,next(k for k in K if k.endswith("biases")),np.uint16)
B=arr(b,bo,bh,next(k for k in bh if k!="__metadata__"),np.uint16); R=B.shape[0]; assert R==w.shape[0]
i=np.sort(np.random.default_rng(1).integers(0,R,20000)); W=w[i]
d=((W[:,:,None]>>(4*np.arange(8,dtype=np.uint32)))&15).reshape(len(i),-1,32).astype(np.float32)
x=(d*bf(sc[i])[:,:,None]+bf(bi[i])[:,:,None]).reshape(len(i),-1); y=bf(B[i])
c=(x*y).sum(1)/np.maximum(np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1),1e-12)
print("行",R,"有限",bool(np.isfinite(y).all()),"cos 中央値 %.4f 最小 %.4f"%(np.median(c),c.min())," ずらした行との cos %.4f"%np.median((x*np.roll(y,1,0)).sum(1)/np.maximum(np.linalg.norm(x,axis=1)*np.linalg.norm(np.roll(y,1,0),axis=1),1e-12)))
