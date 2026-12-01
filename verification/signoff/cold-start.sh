#!/bin/sh
# Cold-start entry point for T1 item 9 (testbenches shipped); run by
# `klt signoff --attest 9` from the repository root, and by a third party
# after ./scripts/setup-env.sh (docs/environment.md):
#
#   source .venv/bin/activate && sh verification/signoff/cold-start.sh
#
# Needs uv, iverilog and the pinned sky130A PDK (docs/environment.md); the
# bench's cocotb comes from verification/serializer/requirements.txt via uv
# on a pinned CPython 3.12 (the CI interpreter; cocotb 2.0.1 refuses newer
# Pythons), so the cold start does not depend on the host's uv default.
# Digital leg: cocotb/Icarus serializer bench, good leg plus negative control.
# Analog leg: the PDK smoke request through `klt sim` (3 process corners;
# with KLT_SIM_BACKEND=batch this goes to the batch fleet, never a local
# ngspice loop). Scratch output lives in a temp dir; committed results are
# not rewritten.
set -eu

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

uv run --python 3.12 --no-project --with-requirements verification/serializer/requirements.txt \
    python verification/serializer/runner.py --out "$scratch/serializer.json"
set -- sim/pdk-smoke/request.json -o "$scratch/sim" --report-out "$scratch/sim-report.json"
if [ "${KLT_SIM_BACKEND:-}" = batch ]; then
    set -- "$@" --wait-for-capacity 600
fi
klt sim "$@"
