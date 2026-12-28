"""Has every planned run finished or failed twice? usage: finish.py <config name>

Only then is results/<name>_complete.json written, which ends the run on the GPU machine.
"""

import json
import sys

from degrees import lock


def main(name: str) -> dict:
    out = lock.verify(name)
    (lock.ROOT / f"results/{name}_complete.json").write_text(json.dumps(out))
    print(len(out["done"]), "done,", len(out["failed"]), "failed twice", flush=True)
    return out


if __name__ == "__main__":
    main(sys.argv[1])
