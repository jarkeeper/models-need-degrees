#!/bin/sh
# The final runs, unattended, on the GPU machine. usage: final.sh
# A miniature run on validation must finish without a fault first. A failed run is tried once more.
# When the final runs end it writes /root/logs/done, so the watcher on the Mac copies everything back and
# deletes the machine. If the miniature run fails it stops there for a look, and the timer still applies.
cd /root/mnd || exit 1
py="$HOME/.local/bin/uv run --no-sync python"
bad() { ls results/runs/$1/*.failed 2>/dev/null | wc -l; }
$py scripts/run.py configs/rehearse_final.toml > /root/logs/rehearse.log 2>&1
n=$(ls results/runs/rehearse_final/*.json 2>/dev/null | wc -l)
if [ "$n" -ne 10 ] || [ "$(bad rehearse_final)" -ne 0 ]; then
  echo "rehearsal: $n of 10 results, held for a look" > /root/logs/gate
  exit 1
fi
echo "rehearsal passed, final runs started $(date -u +%T)" > /root/logs/gate
$py scripts/run.py configs/final.toml > /root/logs/final.log 2>&1
code=$?
if [ "$code" -ne 0 ] || [ "$(bad final)" -ne 0 ]; then
  $py scripts/run.py configs/final.toml > /root/logs/final_again.log 2>&1
  code=$?
fi
echo "exit $code, $(ls results/runs/final/*.json | wc -l) of 100 results, $(bad final) failed" > /root/logs/done
