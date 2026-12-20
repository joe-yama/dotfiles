#!/bin/zsh
# run_all.sh — 3 候補の順序反転 2 周 (1 周目 Q F G、2 周目 G F Q)。各アーム: bench_ab (速度/品質/拒否) → omp 3 課題
set -u
EV=${EV:-$TMPDIR/omp-eval}  # このディレクトリを作業場所にコピーして使う (venv/ omp-agent/ bench/ runs/ results/ をここに作る)
OUT=$EV/results; mkdir -p $OUT
cd $EV/bench
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $OUT/run_all.log; }

model_of() { case $1 in
  Q) echo AtomicChat/Qwen4-35B-A3B-Uncensored-MLX-AD-8bit ;;
  F) echo AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw ;;
  G) echo Muse-Glimmer-1.5-30B-Uncensored-QAD-Q4-MLX ;; esac; }

arm() { # arm round
  local a=$1 r=$2 m=$(model_of $1)
  log "=== arm $a round $r ($m) ==="
  $EV/server.sh start $a 2>&1 | tee -a $OUT/run_all.log
  if [[ $a == G ]]; then
    think='{"chat_template_kwargs":{"reasoning_effort":"xhigh"}}'
    nothink='{"chat_template_kwargs":{"reasoning_effort":"low"}}'
    pg='omlx serve'
  else
    think='{"chat_template_kwargs":{"enable_thinking":true},"enable_thinking":true}'
    nothink='{"chat_template_kwargs":{"enable_thinking":false},"enable_thinking":false}'
    pg='mlx-serve serve'
  fi
  python3 bench_ab.py --base http://127.0.0.1:11234 --model "$m" --arm ${a} --out $OUT/${a}_r${r}.json \
    --think "$think" --nothink "$nothink" --runs 3 --mem-pgrep "$pg" --refusal 2>&1 | tee -a $OUT/run_all.log
  python3 $EV/agentic.py $a "$m" $r 2>&1 | tee -a $OUT/run_all.log
  $EV/server.sh stop | tee -a $OUT/run_all.log
  log "cooldown 90s"; sleep 90
}

nohup /bin/zsh $EV/bench/memsample.sh $OUT/memsample.txt > /dev/null 2>&1 &
MEM_PID=$!
trap 'kill $MEM_PID 2>/dev/null; $EV/server.sh stop >/dev/null 2>&1' EXIT

for a in Q F G; do arm $a 1; done
for a in G F Q; do arm $a 2; done
log "ALL DONE"
