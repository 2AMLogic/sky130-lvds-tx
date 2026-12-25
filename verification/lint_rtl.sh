#!/usr/bin/env bash
# Lint rtl/*.v with Verilator. Exits non-zero when rtl/ has no .v files.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
shopt -s failglob
files=("$root"/rtl/*.v)
command -v verilator >/dev/null || { echo "error: verilator not found on PATH" >&2; exit 2; }
verilator --lint-only -Wall "${files[@]}"
echo "lint_rtl: ${#files[@]} file(s) clean"
