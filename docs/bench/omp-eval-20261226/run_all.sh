#!/bin/zsh
# run_all.sh — F (Flash-Next 現行) と N (NemoChonk Nano) の交互 2 周 (F 試走 → N → F → N → F)。
# 各アーム: bench_ab (速度/品質/拒否) → omp 6 課題。事前に local.mlx-serve を bootout しておく。
set -u
EV=$(cd $(dirname $0) && pwd)
OUT=$EV/results; mkdir -p $OUT
cd $EV/bench
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $OUT/run_all.log; }

model_of() { case $1 in
  F) echo AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw ;;
  N) echo mjsxi/NemoChonk-Nano-MXFP4-MLX-Serve-8bit-Abliterated ;; esac; }
level_of() { case $1 in F) echo xhigh ;; N) echo ${N_LEVEL:-max} ;; esac; }

arm() { # arm round [tasks]
  local a=$1 r=$2 only=${3:-} m=$(model_of $1) lv=$(level_of $1)
  log "=== arm $a round $r ($m, thinking $lv) ${only} ==="
  $EV/server.sh stop > /dev/null 2>&1; $EV/server.sh start $a 2>&1 | tee -a $OUT/run_all.log
  if [[ $a == N ]]; then  # off が無いので最小の low で代用
    think='{"reasoning_effort":"max"}'; nothink='{"reasoning_effort":"low"}'
  else
    think='{"chat_template_kwargs":{"enable_thinking":true},"enable_thinking":true}'
    nothink='{"chat_template_kwargs":{"enable_thinking":false},"enable_thinking":false}'
  fi
  python3 bench_ab.py --base http://127.0.0.1:11234 --model "$m" --arm ${a} --out $OUT/${a}_r${r}.json \
    --think "$think" --nothink "$nothink" --runs 3 --mem-pgrep 'mlx-serve serve' --refusal 2>&1 | tee -a $OUT/run_all.log
  python3 $EV/extra.py $a "$m" $r $lv 2>&1 | tee -a $OUT/run_all.log
  python3 $EV/agentic.py $a "$m" $r $lv $only 2>&1 | tee -a $OUT/run_all.log
  $EV/server.sh stop | tee -a $OUT/run_all.log
  log "cooldown 90s"; sleep 90
}

/bin/zsh $EV/bench/memsample.sh $OUT/memsample.txt > /dev/null 2>&1 &
MEM_PID=$!
trap 'kill $MEM_PID 2>/dev/null; $EV/server.sh stop >/dev/null 2>&1' EXIT

# F の 1 周目の t5 / t6 は試走 (取得完了後に実行、単独稼働) の結果を agentic_F_r1.json に入れてある
arm N 1
arm F 1 t1,t2,t3,t4
arm N 2
arm F 2
log "ALL DONE"
