#!/bin/sh
# The final runs, unattended, on the GPU machine. usage: final.sh
# A miniature run on validation must finish without a fault first. A failed run gets one more try, and a run
# that kills the process counts as a failed one.
# Writes /root/logs/done only when every planned run has finished or failed twice. The watcher on the Mac
# then copies everything back and deletes the machine. Otherwise it writes /root/logs/held and waits for a
# look, with the rental timer still running.
cd /root/mnd || exit 1
py="$HOME/.local/bin/uv run --no-sync python"
rm -f /root/logs/done /root/logs/held /root/logs/gate results/final_complete.json results/rehearse_final_complete.json
held() { echo "$1" > /root/logs/held; exit 1; }
$py -c "import sys, torch; sys.exit(not torch.cuda.is_available())" || held "no GPU"
rm -rf results/runs/rehearse_final runs/rehearse_final
$py scripts/run.py configs/rehearse_final.toml > /root/logs/rehearse.log 2>&1 || held "the rehearsal stopped"
$py scripts/finish.py rehearse_final >> /root/logs/rehearse.log 2>&1 || held "the rehearsal is not complete"
grep -q '"failed": \[\]' results/rehearse_final_complete.json || held "the rehearsal had failures"
echo "rehearsal passed, final runs started $(date -u +%T)" > /root/logs/gate
for pass in 1 2 3 4 5 6 7 8 9 10; do
  $py scripts/run.py configs/final.toml >> /root/logs/final.log 2>&1
  if $py scripts/finish.py final >> /root/logs/final.log 2>&1; then
    tail -1 /root/logs/final.log > /root/logs/done
    exit 0
  fi
done
held "runs are still missing after ten passes"
