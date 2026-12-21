#!/bin/zsh
# server.sh start <F|T|N|G> | stop — 評価用に 127.0.0.1:11234 へ 1 モデルだけ立てる
set -u
EV=$(cd $(dirname $0) && pwd)
MS=$HOME/.local/opt/mlx-serve/current/mlx-serve-macos-arm64/mlx-serve
MD=$HOME/.mlx-serve/models
SR=$EV/splash-dl/x/splash-1.9.2-arm64-macos26  # GitHub リリースの tar.gz を展開したもの。起動の形は Homebrew formula と同じ
SPLASH=($SR/python/bin/python3 -s -u $SR/install/launcher.py)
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
  T) # F と同じ重みで n-gram 表だけ BF16 (102GB、mmap)
     nohup $MS serve --model $MD/local-eval/Qwen3.8-Flash-Next-Uncensored-iQ-4.7bpw-PLE16 \
       --host 127.0.0.1 --port 11234 --ctx-size 262144 --timeout 0 \
       --prefix-cache-mem 12GB --prefix-cache-entries ${PCE:-64} > $LOG/server_T.log 2>&1 &
     echo $! > $PIDF ;;
  N) nohup $MS serve --model $MD/mjsxi/NemoChonk-Nano-MXFP4-MLX-Serve-8bit-Abliterated \
       --host 127.0.0.1 --port 11234 --ctx-size 262144 --timeout 0 \
       --prefix-cache-mem 12GB --prefix-cache-entries 64 > $LOG/server_N.log 2>&1 &
     echo $! > $PIDF ;;
  G) # Glimmer 1.5 無検閲 + 公式 DFlash2 下書き、Splash 1.9.2。HOME / TMPDIR を分けて本物の ~/Library に書かせない
     mkdir -p $EV/splash-home $EV/splash-tmp
     HOME=$EV/splash-home TMPDIR=$EV/splash-tmp HF_HUB_OFFLINE=1 nohup ${SPLASH[@]} serve \
       --model Shiftedx/Muse-Glimmer-1.5-30B-Abliterated-QAD-INT4-Vision-MLX \
       --model-dir $MD/Shiftedx/Muse-Glimmer-1.5-30B-Abliterated-QAD-INT4-Vision-MLX \
       --draft-model $MD/meta-models/Muse-Glimmer-1.5-30B-assistant --offline --no-webui \
       --host 127.0.0.1 --port 11234 --max-context 262144 --idle-release off > $LOG/server_G.log 2>&1 &
     echo $! > $PIDF ;;
  esac
  wait_ready
  ;;
stop)
  [[ -f $PIDF ]] && { kill $(cat $PIDF) 2>/dev/null; for i in {1..60}; do kill -0 $(cat $PIDF) 2>/dev/null || break; sleep 1; done; rm -f $PIDF; }
  sleep 5; echo stopped ;;
esac
