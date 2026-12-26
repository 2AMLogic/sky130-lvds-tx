#!/bin/sh
# Forward the request and klt flags only after checking the probe against its source.
set -eu
python3 -I "$(dirname "$0")/gen_probe.py" --check
exec klt sim "$@"
