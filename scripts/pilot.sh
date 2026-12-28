#!/bin/sh
# The whole pilot, unattended, on the GPU machine. usage: pilot.sh <name> <findings in the large runs>
# Always writes /root/logs/<name>.end, so the machine never sits idle waiting for someone.
cd /root/mnd || exit 1
export HF_HUB_OFFLINE=1
py="$HOME/.local/bin/uv run --no-sync python"
step() { echo "$(date -u +%T) $*" >> /root/logs/$name.log; $py "$@" >> /root/logs/$name.log 2>&1; }
name=$1
step scripts/run.py configs/${name}_tune.toml \
  && step scripts/pick_settings.py $name $2 \
  && step scripts/run.py configs/${name}_small.toml \
  && step scripts/run.py configs/${name}_large.toml
echo "exit $?" > /root/logs/$name.end
