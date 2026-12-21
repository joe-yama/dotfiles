#!/bin/zsh
# run_glimmer.sh <条件...> — Glimmer 1.5 無検閲 (G、Splash 1.9.2) を omp 6 課題で測る。条件は ラベル:レベル:周 (例 Gx:xhigh:1 Gm:medium:1)。
# 手順は run_all.sh / run_effort2.sh と同じ: 条件ごとにサーバーを立て直し、間 90 秒。速度・品質 (bench_ab) は xhigh の周だけ。
# 事前に local.mlx-serve を bootout しておく。
set -u
EV=$(cd $(dirname $0) && pwd); OUT=$EV/results; LOGF=$OUT/run_glimmer.log
M=Shiftedx/Muse-Glimmer-1.5-30B-Abliterated-QAD-INT4-Vision-MLX
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $LOGF; }
curl -s -m 3 http://127.0.0.1:11234/v1/models >/dev/null && { log "ABORT: 11234 が応答中"; exit 1; }
curl -s -m 3 http://127.0.0.1:8080/health >/dev/null && { log "ABORT: 本番サーバーが動いている (二重常駐になる)"; exit 1; }
caffeinate -i -w $$ &
/bin/zsh $EV/bench/memsample.sh $OUT/memsample_glimmer.txt > /dev/null 2>&1 &
MEM_PID=$!
trap 'kill $MEM_PID 2>/dev/null; $EV/server.sh stop >/dev/null 2>&1' EXIT
for c in $@; do
  a=${c%%:*}; r=${c##*:}; lv=${${c#*:}%:*}
  log "=== arm $a round $r ($M, thinking $lv) ==="
  $EV/server.sh start G 2>&1 | tee -a $LOGF
  if [[ $a == Gx ]]; then
    ( cd $EV/bench && python3 bench_ab.py --base http://127.0.0.1:11234 --model $M --arm G --out $OUT/G_r$r.json \
      --think '{"reasoning_effort":"xhigh"}' --nothink '{"reasoning_effort":"low"}' --runs 3 --mem-pgrep 'engine/splash' --refusal ) 2>&1 | tee -a $LOGF
  fi
  python3 $EV/extra_effort.py $a $M $r $lv 2>&1 | tee -a $LOGF
  python3 $EV/agentic.py $a $M $r $lv 2>&1 | tee -a $LOGF
  $EV/server.sh stop | tee -a $LOGF; log "cooldown 90s"; sleep 90
done
log "GLIMMER DONE"
