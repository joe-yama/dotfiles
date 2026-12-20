#!/bin/zsh
# server.sh start <F|Q|G> | stop — 評価用に 127.0.0.1:11234 へ 1 モデルだけ立てる
set -u
EV=${EV:-$TMPDIR/omp-eval}  # このディレクトリを作業場所にコピーして使う (venv/ omp-agent/ bench/ runs/ results/ をここに作る)
RT=${RT:-$TMPDIR/omp-eval-rt}  # mlx-serve 26.12.6 の展開先と oMLX 0.8.7 の venv
MS=$RT/mlxserve-26.12.6/mlx-serve-macos-arm64/mlx-serve
OMLX=$RT/omlx-venv/bin/omlx
MD=$HOME/.mlx-serve/models
PIDF=$EV/server.pid
LOG=$EV/logs
mkdir -p $LOG

wait_ready() {
  for i in {1..600}; do
    curl -sf -m 2 http://127.0.0.1:11234/v1/models >/dev/null && { echo "ready after ${i}s"; return 0; }
    sleep 1
  done
  echo "NOT READY"; return 1
}

case $1 in
start)
  arm=$2
  case $arm in
  F) nohup $MS serve --model $MD/AinsleyMarkov/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-iQ-MLX-4.7bpw \
       --host 127.0.0.1 --port 11234 --ctx-size 262144 --timeout 0 \
       --prefix-cache-mem 12GB --prefix-cache-entries 64 > $LOG/server_F.log 2>&1 &
     echo $! > $PIDF ;;
  Q) nohup $MS serve --model $MD/AtomicChat/Qwen4-35B-A3B-Uncensored-MLX-AD-8bit \
       --host 127.0.0.1 --port 11234 --ctx-size 262144 --timeout 0 \
       --prefix-cache-mem 12GB --prefix-cache-entries 64 > $LOG/server_Q.log 2>&1 &
     echo $! > $PIDF ;;
  G) nohup $OMLX serve --model-dir $MD/jongstra --host 127.0.0.1 --port 11234 \
       --memory-guard off > $LOG/server_G.log 2>&1 &
     echo $! > $PIDF ;;
  esac
  wait_ready
  if [[ $arm == G ]]; then
    curl -s -m 30 -X PUT -H 'Content-Type: application/json' \
      --data-binary @$EV/omlx-glimmer-settings.json \
      http://127.0.0.1:11234/admin/api/models/Muse-Glimmer-1.5-30B-Uncensored-QAD-Q4-MLX/settings; echo
  fi
  ;;
stop)
  [[ -f $PIDF ]] && { kill $(cat $PIDF) 2>/dev/null; for i in {1..60}; do kill -0 $(cat $PIDF) 2>/dev/null || break; sleep 1; done; rm -f $PIDF; }
  sleep 5; echo stopped ;;
esac
