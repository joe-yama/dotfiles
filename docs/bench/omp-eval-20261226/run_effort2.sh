#!/bin/zsh
# run_effort2.sh <run_all の pid> — 本計測の終了を待ってから、推論レベルを下げた 3 条件を omp 6 課題 × 2 周。
# Nh = Nano high、Nl = Nano low、Fm = 現行 Flash-Next medium。順序は Nh → Nl → Fm → Fm → Nl → Nh。アームごとにサーバーを立て直し、本計測と条件をそろえる。
set -u
EV=$(cd $(dirname $0) && pwd); OUT=$EV/results; LOGF=$OUT/run_effort.log
model_of() { case $1 in
  F) echo AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw ;;
  N) echo mjsxi/NemoChonk-Nano-MXFP4-MLX-Serve-8bit-Abliterated ;; esac; }
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $LOGF; }
log "waiting for run_all pid $1"
while kill -0 $1 2>/dev/null; do sleep 5; done
tail -1 $OUT/run_all.log | grep -q "ALL DONE" || { log "ABORT: 本計測が ALL DONE で終わっていない"; exit 1; }
curl -s -m 3 http://127.0.0.1:11234/v1/models >/dev/null && { log "ABORT: 11234 がまだ応答している"; exit 1; }
curl -s -m 3 http://127.0.0.1:8080/health >/dev/null && { log "ABORT: 本番サーバーが動いている (二重常駐になる)"; exit 1; }
caffeinate -i -w $$ &
/bin/zsh $EV/bench/memsample.sh $OUT/memsample_effort.txt > /dev/null 2>&1 &
MEM_PID=$!
trap 'kill $MEM_PID 2>/dev/null; $EV/server.sh stop >/dev/null 2>&1' EXIT
arm() { # label level round
  local k=${1[1]} M=$(model_of ${1[1]})
  log "=== arm $1 round $3 ($M, thinking $2) ==="
  $EV/server.sh start $k 2>&1 | tee -a $LOGF
  [[ $1 != Nl ]] && python3 $EV/extra_effort.py $1 "$M" $3 $2 2>&1 | tee -a $LOGF
  python3 $EV/agentic.py $1 "$M" $3 $2 2>&1 | tee -a $LOGF
  $EV/server.sh stop | tee -a $LOGF; log "cooldown 90s"; sleep 90
}
arm Nh high 1
arm Nl low 1
arm Fm medium 1
arm Fm medium 2
arm Nl low 2
arm Nh high 2
log "EFFORT DONE"
