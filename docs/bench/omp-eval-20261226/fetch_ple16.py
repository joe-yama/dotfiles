"""BF16 の n-gram 表 (airagrp パック、mlx-serve の変換スクリプト製) だけを試験用フォルダへ取得し SHA-256 を照合する。中断後は先頭から取り直す。"""
import hashlib, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
D=os.path.expanduser("~/.mlx-serve/models/local-eval/Qwen3.8-Flash-Next-Uncensored-iQ-4.7bpw-PLE16"); os.makedirs(D,exist_ok=True)
U="https://huggingface.co/airagrp/Qwen3.8-Flash-Next-mixed-iQ5-Q8-ple16-mlx-serve/resolve/af5fc98deca9751ad907eb8d63f21d56109d333c/ngram_table.bin"
SIZE=102400491704; SHA="471c65d4a2cd89b5aac623518f2dd9d47152b7dd287c80176976eaf09a70541c"; STEP=128<<20
F=f"{D}/ngram_table.bin"; P=F+".partial"; done=0; t0=time.time()
if not os.path.exists(F):
    fd=os.open(P,os.O_RDWR|os.O_CREAT,0o644)
    def get(a):
        b=min(a+STEP,SIZE)
        for t in range(8):
            try:
                r=urllib.request.urlopen(urllib.request.Request(U,headers={"Range":f"bytes={a}-{b-1}"}),timeout=60); assert r.status==206; pos=a
                while pos<b:
                    c=r.read(1<<20)
                    if not c: raise IOError("short")
                    os.pwrite(fd,c,pos); pos+=len(c)
                return b-a
            except Exception as e: err=e; time.sleep(2*(t+1))
        raise RuntimeError((a,err))
    with ThreadPoolExecutor(16) as ex:
        for i,n in enumerate(ex.map(get,range(0,SIZE,STEP))):
            done+=n
            if i%80==79: print(f"{done/1e9:.0f} GB {done/1e6/(time.time()-t0):.0f} MB/s",flush=True)
    os.close(fd); assert os.path.getsize(P)==SIZE; os.rename(P,F)
print(f"取得完了 {time.time()-t0:.0f}s",flush=True)
with open(F,"rb") as x: ok=hashlib.file_digest(x,"sha256").hexdigest()==SHA
print("SHA-256 一致" if ok else "SHA-256 不一致"); sys.exit(0 if ok else 1)
