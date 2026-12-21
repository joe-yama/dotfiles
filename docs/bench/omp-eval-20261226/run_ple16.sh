#!/bin/zsh
# run_ple16.sh — 現行 (F) と本体の重みが同じで n-gram 表だけ BF16 の T を測る。F の値は同じ日の午前の計測を使う。
#   採点 (prefix cache 0、ple_score.py、ゆらぎの確認に 40 窓を 2 回) → T xhigh 6 課題 → Tm medium t4 × 2 → T xhigh 6 課題
# Tm を t4 だけ測るのは、F の medium が 2 周とも同じ箇所を落とした課題だから。事前に local.mlx-serve を bootout しておく。
set -u
EV=$(cd $(dirname $0) && pwd); OUT=$EV/results; LOGF=$OUT/run_ple16.log
M=local-eval/Qwen3.8-Flash-Next-Uncensored-iQ-4.7bpw-PLE16; U=http://127.0.0.1:11234
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a $LOGF; }
curl -s -m 3 $U/v1/models >/dev/null && { log "ABORT: 11234 が応答中"; exit 1; }
curl -s -m 3 http://127.0.0.1:8080/health >/dev/null && { log "ABORT: 本番サーバーが動いている (二重常駐になる)"; exit 1; }
caffeinate -i -w $$ &
/bin/zsh $EV/bench/memsample.sh $OUT/memsample_ple16.txt > /dev/null 2>&1 &
MEM_PID=$!
trap 'kill $MEM_PID 2>/dev/null; $EV/server.sh stop >/dev/null 2>&1' EXIT
TH='{"chat_template_kwargs":{"enable_thinking":true},"enable_thinking":true}'; NT='{"chat_template_kwargs":{"enable_thinking":false},"enable_thinking":false}'
log "=== 採点 ==="; PCE=0 $EV/server.sh start T 2>&1 | tee -a $LOGF
for x in "ple_f16.json" "ple_f16_a.json 40" "ple_f16_b.json 40"; do python3 $EV/ple_score.py run $U $M $OUT/${=x} 2>&1 | tee -a $LOGF; done
python3 $EV/ple_score.py cmp $OUT/ple_f16.json $OUT/ple_q4.json 2>&1 | tee -a $LOGF
log "ゆらぎ"; python3 $EV/ple_score.py cmp $OUT/ple_f16_a.json $OUT/ple_f16_b.json 2>&1 | tail -1 | tee -a $LOGF
$EV/server.sh stop | tee -a $LOGF; [[ ${1:-} == score ]] && exit 0
for c in T:xhigh:1 Tm:medium:1:t4 Tm:medium:2:t4 T:xhigh:2; do
  p=(${(s.:.)c}); a=$p[1] lv=$p[2] r=$p[3] only=${p[4]:-}
  log "=== arm $a round $r (thinking $lv) $only ==="; $EV/server.sh start T 2>&1 | tee -a $LOGF
  if [[ $a == T ]]; then
    ( cd $EV/bench && python3 bench_ab.py --base $U --model $M --arm T --out $OUT/T_r$r.json --think $TH --nothink $NT --runs 3 --mem-pgrep 'mlx-serve serve' --refusal ) 2>&1 | tee -a $LOGF
    python3 $EV/extra.py $a $M $r $lv 2>&1 | tee -a $LOGF
  fi
  python3 $EV/agentic.py $a $M $r $lv $only 2>&1 | tee -a $LOGF
  $EV/server.sh stop | tee -a $LOGF; log "cooldown 90s"; sleep 90
done
log "PLE16 DONE"
