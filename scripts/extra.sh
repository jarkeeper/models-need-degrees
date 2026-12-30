#!/bin/sh
# The extra runs, unattended, on the GPU machine. usage: extra.sh    Works like final.sh.
cd /root/mnd || exit 1
py="$HOME/.local/bin/uv run --no-sync python"
rm -f /root/logs/done /root/logs/held /root/logs/gate results/extra_complete.json results/rehearse_extra_complete.json
held() { echo "$1" > /root/logs/held; exit 1; }
$py -c "import sys, torch; sys.exit(not torch.cuda.is_available())" || held "no GPU"
rm -rf results/runs/rehearse_extra runs/rehearse_extra
$py scripts/extra.py run rehearse_extra > /root/logs/rehearse.log 2>&1 || held "the rehearsal stopped"
$py scripts/extra.py finish rehearse_extra >> /root/logs/rehearse.log 2>&1 || held "the rehearsal is not complete"
grep -q '"failed": \[\]' results/rehearse_extra_complete.json || held "the rehearsal had failures"
echo "rehearsal passed, extra runs started $(date -u '+%F %T') UTC" > /root/logs/gate
for pass in 1 2 3 4 5; do
  $py scripts/extra.py run extra >> /root/logs/extra.log 2>&1
  if $py scripts/extra.py finish extra >> /root/logs/extra.log 2>&1; then
    tail -1 /root/logs/extra.log > /root/logs/done
    exit 0
  fi
done
held "runs are still missing after five passes"
