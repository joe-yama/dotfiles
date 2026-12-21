#!/bin/zsh
# run_supp.sh <run_effort2 の pid> — 追加計測の後に supp.py を回す
EV=$(cd $(dirname $0) && pwd); L=$EV/results/run_supp.log
while kill -0 $1 2>/dev/null; do sleep 5; done
tail -1 $EV/results/run_effort.log | grep -q "EFFORT DONE" || { echo "ABORT: 追加計測が完走していない" | tee -a $L; exit 1; }
curl -s -m 3 http://127.0.0.1:11234/v1/models >/dev/null && { echo "ABORT: 11234 が応答中" | tee -a $L; exit 1; }
trap '$EV/server.sh stop >/dev/null 2>&1' EXIT
$EV/server.sh start N | tee -a $L
python3 $EV/supp.py 2>&1 | tee -a $L
echo "SUPP DONE" | tee -a $L
