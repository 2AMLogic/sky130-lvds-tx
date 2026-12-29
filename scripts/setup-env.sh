#!/usr/bin/env bash
#
# scripts/setup-env.sh -- pin and provision this repo's verification
# environment.
#
#   1. Creates a local .venv (Python) and installs `klayout-tools` (`klt`)
#      into it at the pinned git revision below -- with `--no-deps`, so the
#      venv can also carry the pinned `klayout` module (see below), which
#      klt's own dependency floor (`klayout>=0.30`) forbids.
#      Also installs the pinned `klayout` module: it, not `klt`, serialises
#      the generated layout bytes (issue #104).
#   2. Creates a second venv `.venv-pnr` beside it and installs `klt` there
#      with its dependency floor satisfied normally (no `--no-deps`) on the
#      pinned `klayout` 0.30.x module -- the pair `klt place-and-route`
#      needs (spec/decisions/0005-split-pnr-venv-pin.md; upstream
#      klayout-tools#5768). The attest/CI pair from step 1 stays untouched.
#   3. Installs the pinned Yosys build (YoWASP wheel) into that .venv and
#      verifies its WebAssembly module's sha256 -- the mapper identity that
#      `yosys -V` does NOT report (issue #143) -- then exposes it as
#      `.venv/bin/yosys`.
#   4. Fetches the pinned `sky130A` PDK version via `ciel` into
#      `${PDK_ROOT:-$HOME/.ciel}` and verifies the installed tree's open_pdks
#      revision (its `SOURCES` file) matches the pin.
#   5. Reports -- with an actionable message, never a Python traceback --
#      which of `iverilog`, `openroad` are missing from `$PATH`.
#
# Exit codes:
#   0  both venvs + klt + yosys + PDK provisioned. iverilog/openroad may
#      still be individually reported missing (see the toolchain summary) --
#      this is not itself a failure, since PDK-heavy legs (synthesis, P&R)
#      are documented as locally-run-and-recorded, not a CI/setup
#      requirement. P&R specifically needs `openroad`; see
#      docs/environment.md.
#   1  venv creation (.venv or .venv-pnr), klt install, pinned-yosys
#      install/verification, or PDK fetch failed.
#
# Usage:
#   ./scripts/setup-env.sh
#   ./scripts/setup-env.sh --pdk-root=/custom/path
#
# The resolved versions this script pins are recorded in
# docs/environment.md -- update both together if you re-pin.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}" || exit 1

# --- pinned versions -- keep in sync with docs/environment.md -------------
# Every constant in this block must appear in that doc's "Pinned versions"
# table. Keep assignments in plain NAME="value" form so a checker can parse them.
KLT_VERSION="0.10.0"
# The klayout module is pinned alongside klt because it, not klt, serialises
# the generated layout bytes: `gen_driver_pad.py` runs under this module and
# a 0.30.x module re-encodes two TEXT `MAG` records in the stock pad-frame
# cell, so the committed GDS would stop regenerating byte-identically
# (issue #104). `klayout-tools==0.10.0` declares `klayout>=0.30`, which the
# byte-reproducibility pin below violates on purpose -- so klt is installed
# `--no-deps` on top of it (its two other runtime dependencies,
# `jsonschema>=4.0` and `pyyaml>=6`, are installed explicitly; without
# pyyaml klt 0.10.x exits 1 at start-up, issue #181). klt's envelope output
# does not depend on the module version (verified under 0.28.17 and 0.30.13
# in issue #104), so only the byte-writing interpreter is held back.
# Wheels: klayout 0.28.17.post1 ships CPython 3.10-3.12 only (no cp313).
KLAYOUT_VERSION="0.28.17.post1"
# The dedicated P&R venv's klayout module
# (spec/decisions/0005-split-pnr-venv-pin.md): klt 0.9.1's place-and-route
# std-cell GDS merge needed a 0.30.x-only API (`Layout.read_bytes`, upstream
# klayout-tools#5768); at 0.10.0 the merge no longer does, but the split
# stays until 0005's collapse is decided on its own, and the committed digital
# DRC/LVS/ERC envelopes were produced under this 0.30.x module. The
# attest/CI venv above holds klayout back at 0.28.17.post1 for
# byte-reproducible GDS writes (issue #104). Pinned exactly -- not `>=0.30`
# -- so the P&R toolchain does not drift the next time a 0.30.x ships. The
# P&R venv reuses this same klt pin (`KLT_VERSION`).
# The constant must stay prefixed (`PNR_*`): check-driver-pad-gds.sh parses
# the bare `KLAYOUT_VERSION` above with a ^-anchored sed, which a second
# bare assignment would break.
PNR_KLAYOUT_VERSION="0.30.13"
CIEL_VERSION="2.6.1"
CIEL_PDK_FAMILY="sky130"
# Libraries enabled alongside the primitives: the standard cells and the I/O
# library (the pad path) are both needed by this block.
CIEL_LIBRARIES="sky130_fd_pr sky130_fd_io sky130_fd_sc_hd"
CIEL_SKY130_VERSION="f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7"
# Yosys is pinned as a YoWASP PyPI wheel, not as a host package. The wheel is
# `py3-none-any` and ships a single WebAssembly module,
# `yowasp_yosys/yosys.wasm`, which contains Yosys *and* the `abc` mapper
# compiled into it -- so two hosts on the same pinned version execute a
# byte-identical mapper. A host-built `yosys` does not have that property:
# `yosys -V` names the Yosys version but says nothing about the embedded abc
# build, and issue #141 measured two hosts at the same nominal `yosys -V`
# mapping the same design to 1204 vs. 1105 instances. So the pin below is
# checked by CONTENT (the wasm sha256), not by version string.
YOWASP_YOSYS_VERSION="0.68.0.0.post1208"
YOWASP_YOSYS_WASM_SHA256="e37a7e65e3fa4efbbd64a9c1b0e906be16cdc6c4d5273109d17537f78449f38c"
# ----------------------------------------------------------------------------

PDK_ROOT="${PDK_ROOT:-${HOME}/.ciel}"
# The revision the installed tree is checked against. Defaults to the pin;
# overriding it is the negative control for the mismatch check (it must make
# this script exit non-zero) and is never a way to re-pin.
EXPECTED_OPEN_PDKS_REV="${SETUP_ENV_EXPECTED_OPEN_PDKS_REV:-${CIEL_SKY130_VERSION}}"
VENV_DIR="${REPO_ROOT}/.venv"
PNR_VENV_DIR="${REPO_ROOT}/.venv-pnr"

for arg in "$@"; do
  case "${arg}" in
    --pdk-root)
      echo "error: --pdk-root requires a value, e.g. --pdk-root=/path" >&2
      exit 1
      ;;
    --pdk-root=*)
      PDK_ROOT="${arg#--pdk-root=}"
      ;;
    -h|--help)
      sed -n '2,42p' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *)
      echo "unknown option: ${arg}" >&2
      exit 1
      ;;
  esac
done

# create_venv <dir>: create a Python venv at <dir> from the interpreter
# selected in step 1, falling back to `uv venv` when the venv module has no
# ensurepip (Debian/Ubuntu without python3-venv; installing that package is
# a host change this script must not ask for). Both venvs share this path so
# the selection + fallback logic exists exactly once.
create_venv() {
  local dir="$1"
  if [ -d "${dir}" ]; then
    echo "reusing existing ${dir}"
  else
    rm -rf "${dir}"
    if ! "${PYTHON_BIN}" -m venv "${dir}" >/dev/null 2>&1; then
      rm -rf "${dir}"
      if command -v uv >/dev/null 2>&1 \
          && uv venv --seed --python "${PYTHON_BIN}" "${dir}" >/dev/null; then
        echo "venv module unavailable; created ${dir} with uv"
      else
        echo "FATAL: 'python3 -m venv ${dir}' failed and 'uv venv' is not"
        echo "  available as a fallback."
        echo "  -> on Debian/Ubuntu: 'apt-get install python3-venv', or install uv."
        return 1
      fi
    fi
    echo "created ${dir}"
  fi
  if [ ! -x "${dir}/bin/python3" ]; then
    echo "FATAL: ${dir}/bin/python3 not found after venv creation -- venv looks corrupt."
    echo "  -> remove ${dir} and re-run this script."
    return 1
  fi
  return 0
}

status=0

echo "== 1/5 python venv =="
# Two interpreter constraints: cocotb 2.x (pinned by klt) refuses to build on
# Python > 3.13, and the pinned klayout wheel (KLAYOUT_VERSION below) ships
# CPython 3.10-3.12 wheels only -- on 3.13+ pip would fall back to building
# klayout's C++ sdist, which is not a supported setup. Pick a compatible
# interpreter up front so either failure surfaces here, as an actionable
# message, rather than as a pip build-backend traceback in step 2.
PYTHON_BIN=""
for candidate in python3.12 python3.11 python3.10 python3; do
  found="$(command -v "${candidate}" || true)"
  if [ -z "${found}" ]; then
    continue
  fi
  ver="$("${found}" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")' 2>/dev/null)"
  major="${ver%%.*}"
  minor="${ver##*.}"
  if [ "${major}" = "3" ] && [ "${minor}" -le 12 ] 2>/dev/null; then
    PYTHON_BIN="${found}"
    break
  fi
done

if [ -z "${PYTHON_BIN}" ]; then
  echo "FATAL: no Python <= 3.12 interpreter found on \$PATH."
  echo "  cocotb 2.x (the version klt pins) refuses to build on Python"
  echo "  3.14+, and the pinned klayout wheel (${KLAYOUT_VERSION}) ships"
  echo "  CPython 3.10-3.12 wheels only -- 3.13 would need an sdist build."
  echo "  -> install a compatible interpreter, e.g.:"
  echo "       brew install python@3.12   (macOS/Homebrew)"
  echo "       uv python install 3.12     (if 'uv' is available)"
  echo "       apt-get install python3.12 (Debian/Ubuntu with deadsnakes/backports)"
  echo "     then re-run this script; it prefers python3.12 > 3.11 >"
  echo "     3.10 > plain python3 automatically once one exists on \$PATH."
  exit 1
fi
echo "python3: $(${PYTHON_BIN} --version 2>&1) (${PYTHON_BIN})"

if ! create_venv "${VENV_DIR}"; then
  exit 1
fi

VENV_PY="${VENV_DIR}/bin/python3"
VENV_PIP="${VENV_DIR}/bin/pip"

echo
echo "== 2/5 klayout-tools (klt ${KLT_VERSION}) + klayout (${KLAYOUT_VERSION}) =="
if ! "${VENV_PY}" -m pip --version >/dev/null 2>&1; then
  echo "FATAL: pip is not available inside ${VENV_DIR}."
  echo "  -> remove ${VENV_DIR} and re-run this script (venv bootstrap likely"
  echo "     failed partway through)."
  exit 1
fi

if ! "${VENV_PIP}" install --quiet --upgrade pip; then
  echo "WARNING: could not upgrade pip in ${VENV_DIR}; continuing with the"
  echo "  version venv bundled."
fi

# The pinned klayout module goes in FIRST (klt's dependency floor
# `klayout>=0.30` would conflict with it); klt then goes on top with
# `--no-deps`, with its two other runtime dependencies (`jsonschema>=4.0`
# and `pyyaml>=6`, which 0.10.0 added) installed explicitly.
# Why the older module wins: see the KLAYOUT_VERSION comment in the pin
# block above.
if ! "${VENV_PIP}" install --quiet \
    "klayout==${KLAYOUT_VERSION}" "jsonschema>=4.0" "pyyaml>=6" \
    cocotb "ciel==${CIEL_VERSION}"; then
  echo "FATAL: failed to install klayout/jsonschema/pyyaml/cocotb/ciel into ${VENV_DIR}."
  echo "  -> common causes: no network access to PyPI, or no C/C++"
  echo "     toolchain for a dependency's native build (install Xcode CLI"
  echo "     tools on macOS: 'xcode-select --install'; build-essential on"
  echo "     Debian/Ubuntu)."
  echo "  -> re-run with the venv's own pip for a full traceback:"
  echo "       ${VENV_PIP} install \"klayout==${KLAYOUT_VERSION}\" \"jsonschema>=4.0\" \"pyyaml>=6\" cocotb ciel==${CIEL_VERSION}"
  exit 1
fi

if ! "${VENV_PIP}" install --quiet --no-deps \
    "klayout-tools==${KLT_VERSION}"; then
  echo "FATAL: failed to install klayout-tools==${KLT_VERSION} into ${VENV_DIR}."
  echo "  -> common causes: no network access to PyPI."
  echo "  -> re-run with the venv's own pip for a full traceback:"
  echo "       ${VENV_PIP} install --no-deps \"klayout-tools==${KLT_VERSION}\""
  exit 1
fi
INSTALLED_KLT_VERSION="$("${VENV_PY}" -m klayout_tools.cli --version 2>/dev/null || true)"
INSTALLED_KLT_VERSION="${INSTALLED_KLT_VERSION#klt }"
echo "installed: klt ${INSTALLED_KLT_VERSION:-(version unknown)} (pinned klayout-tools==${KLT_VERSION})"
INSTALLED_KLAYOUT_VERSION="$("${VENV_PY}" -c 'import klayout; print(klayout.__version__)' 2>/dev/null || true)"
echo "installed: klayout ${INSTALLED_KLAYOUT_VERSION:-(version unknown)} (pinned klayout==${KLAYOUT_VERSION})"
echo "activate with: source ${VENV_DIR}/bin/activate"

echo
echo "== 3/5 yosys (YoWASP ${YOWASP_YOSYS_VERSION}) =="
# Why a wheel and not the host's `yosys`: see the pin block at the top of this
# file. The check below is the load-bearing half -- it verifies the *content*
# of the WebAssembly module (Yosys + its embedded `abc`), which is the mapper
# identity `yosys -V` does not expose.
if ! "${VENV_PIP}" install --quiet "yowasp-yosys==${YOWASP_YOSYS_VERSION}"; then
  echo "FATAL: failed to install yowasp-yosys==${YOWASP_YOSYS_VERSION} into ${VENV_DIR}."
  echo "  -> common causes: no network access to PyPI, or a proxy that"
  echo "     rejects the ~40 MB wheel download."
  echo "  -> re-run with the venv's own pip for a full traceback:"
  echo "       ${VENV_PIP} install \"yowasp-yosys==${YOWASP_YOSYS_VERSION}\""
  exit 1
fi

WASM_INFO="$("${VENV_PY}" - <<'PY'
import hashlib
import os
import sys

try:
    import yowasp_yosys
except Exception as exc:  # pragma: no cover - reported, never raised at user
    print(f"ERROR\t{exc}")
    sys.exit(0)

path = os.path.join(os.path.dirname(yowasp_yosys.__file__), "yosys.wasm")
if not os.path.isfile(path):
    print(f"ERROR\tno yosys.wasm at {path}")
    sys.exit(0)

digest = hashlib.sha256()
with open(path, "rb") as handle:
    for chunk in iter(lambda: handle.read(1 << 20), b""):
        digest.update(chunk)
print(f"OK\t{path}\t{digest.hexdigest()}")
PY
)"

case "${WASM_INFO}" in
  OK*)
    WASM_PATH="$(printf '%s' "${WASM_INFO}" | cut -f2)"
    WASM_SHA="$(printf '%s' "${WASM_INFO}" | cut -f3)"
    ;;
  *)
    echo "FATAL: could not locate the installed YoWASP Yosys WebAssembly module."
    echo "  detail: $(printf '%s' "${WASM_INFO}" | cut -f2-)"
    echo "  -> remove ${VENV_DIR} and re-run this script."
    exit 1
    ;;
esac

if [ "${WASM_SHA}" != "${YOWASP_YOSYS_WASM_SHA256}" ]; then
  echo "FATAL: pinned Yosys/ABC build identity does NOT match."
  echo "  module:   ${WASM_PATH}"
  echo "  expected: sha256:${YOWASP_YOSYS_WASM_SHA256}"
  echo "  actual:   sha256:${WASM_SHA}"
  echo "  -> this is exactly the failure the pin exists to catch: a different"
  echo "     mapper build maps the same RTL to a different instance count and"
  echo "     can move a timing-closure verdict across the threshold (issue"
  echo "     #141 measured 1.06 ns of setup slack at ss_n40C_1v28). Do NOT"
  echo "     mint evidence records from this environment."
  echo "  -> re-pin deliberately (update YOWASP_YOSYS_VERSION and"
  echo "     YOWASP_YOSYS_WASM_SHA256 here and the matching row in"
  echo "     docs/environment.md together), or remove ${VENV_DIR} and re-run."
  exit 1
fi
echo "yosys.wasm: sha256:${WASM_SHA} (matches pin)"

# Expose the pinned build under the plain name `yosys`: klt shells out to
# `yosys` by name (klayout_tools/synthesize.py runs `["yosys", "-s", script]`),
# so after `source .venv/bin/activate` the venv's bin/ leads $PATH and the
# pinned build wins over any host install.
if ! ln -sfn "yowasp-yosys" "${VENV_DIR}/bin/yosys"; then
  echo "FATAL: could not link ${VENV_DIR}/bin/yosys -> yowasp-yosys."
  exit 1
fi
echo "linked:     ${VENV_DIR}/bin/yosys -> yowasp-yosys"
echo "reports:    $("${VENV_DIR}/bin/yosys" -V 2>&1 | head -1)"
if command -v yosys >/dev/null 2>&1; then
  echo "note: a host 'yosys' is also on \$PATH ($(command -v yosys)). It is NOT"
  echo "  the pinned build unless it resolves to the link above -- activate the"
  echo "  venv ('source ${VENV_DIR}/bin/activate') before running"
  echo "  'klt synthesize', or the mapper that produced your numbers is"
  echo "  unidentified."
fi

echo
echo "== 4/5 sky130A PDK (ciel ${CIEL_VERSION}, open_pdks ${CIEL_SKY130_VERSION:0:12}) =="
mkdir -p "${PDK_ROOT}"
CIEL_LIB_ARGS=()
for lib in ${CIEL_LIBRARIES}; do
  CIEL_LIB_ARGS+=(-l "${lib}")
done
if "${VENV_DIR}/bin/ciel" enable \
    --pdk-root "${PDK_ROOT}" --pdk-family "${CIEL_PDK_FAMILY}" \
    "${CIEL_LIB_ARGS[@]}" "${CIEL_SKY130_VERSION}"; then
  # Verify the tree we will actually use IS the pinned open_pdks revision: its
  # SOURCES file names the revision it was built from. A missing or different
  # revision is a hard failure, never a silent pass -- a stray tree (e.g. a
  # leftover ~/.volare at the previous pin) must not stand in for the pin.
  SOURCES_FILE="${PDK_ROOT}/sky130A/SOURCES"
  if [ ! -f "${SOURCES_FILE}" ]; then
    echo "FATAL: ${SOURCES_FILE} not found; cannot verify the open_pdks revision."
    status=1
  elif ! grep -q "${EXPECTED_OPEN_PDKS_REV}" "${SOURCES_FILE}"; then
    echo "FATAL: PDK revision mismatch under ${PDK_ROOT}: ${SOURCES_FILE} does not"
    echo "  name the expected open_pdks ${EXPECTED_OPEN_PDKS_REV}. It says:"
    sed 's/^/    /' "${SOURCES_FILE}"
    status=1
  else
    echo "sky130A under ${PDK_ROOT} names open_pdks ${EXPECTED_OPEN_PDKS_REV:0:12} (verified via SOURCES)"
    for lib in ${CIEL_LIBRARIES}; do
      if [ -d "${PDK_ROOT}/sky130A/libs.ref/${lib}" ]; then
        echo "  library ${lib}: present"
      else
        echo "FATAL: library ${lib} missing under ${PDK_ROOT}/sky130A/libs.ref/"
        status=1
      fi
    done
  fi
else
  echo "FATAL: 'ciel enable' failed to fetch sky130 ${CIEL_SKY130_VERSION:0:12}."
  echo "  -> common causes: no network access to GitHub releases, or a rate"
  echo "     limit on unauthenticated GitHub API requests -- set GITHUB_TOKEN"
  echo "     and re-run, or run manually:"
  echo "       ${VENV_DIR}/bin/ciel enable --pdk-root ${PDK_ROOT} --pdk-family ${CIEL_PDK_FAMILY} ${CIEL_LIB_ARGS[*]} ${CIEL_SKY130_VERSION}"
  status=1
fi

echo
echo "== 5/5 P&R venv (klt ${KLT_VERSION} + klayout ${PNR_KLAYOUT_VERSION}, deps satisfied) =="
# The dedicated place-and-route venv
# (spec/decisions/0005-split-pnr-venv-pin.md). A plain `klayout-tools`
# install -- NO `--no-deps` -- so klt's `klayout>=0.30` floor is satisfied
# by the module pinned below: `klt place-and-route` needs a 0.30.x-only API
# at the std-cell GDS merge (`Layout.read_bytes`, klayout-tools#5768). The
# attest/CI venv (step 2) keeps klayout at 0.28.17.post1 for
# byte-reproducible GDS writes and is not touched here. yosys and the PDK
# stay in the attest venv / ${PDK_ROOT}: P&R consumes the PDK through
# PDK_ROOT, which is venv-independent.
if ! create_venv "${PNR_VENV_DIR}"; then
  exit 1
fi
PNR_VENV_PY="${PNR_VENV_DIR}/bin/python3"
PNR_VENV_PIP="${PNR_VENV_DIR}/bin/pip"
if ! "${PNR_VENV_PY}" -m pip --version >/dev/null 2>&1; then
  echo "FATAL: pip is not available inside ${PNR_VENV_DIR}."
  echo "  -> remove ${PNR_VENV_DIR} and re-run this script (venv bootstrap"
  echo "     likely failed partway through)."
  exit 1
fi

if ! "${PNR_VENV_PIP}" install --quiet --upgrade pip; then
  echo "WARNING: could not upgrade pip in ${PNR_VENV_DIR}; continuing with the"
  echo "  version venv bundled."
fi

# Module first, then klt normally (with deps): the already-installed
# klayout==${PNR_KLAYOUT_VERSION} satisfies klt's `klayout>=0.30` floor, so
# pip keeps it instead of re-resolving.
if ! "${PNR_VENV_PIP}" install --quiet "klayout==${PNR_KLAYOUT_VERSION}"; then
  echo "FATAL: failed to install klayout==${PNR_KLAYOUT_VERSION} into ${PNR_VENV_DIR}."
  echo "  -> common causes: no network access to PyPI."
  echo "  -> re-run with the venv's own pip for a full traceback:"
  echo "       ${PNR_VENV_PIP} install \"klayout==${PNR_KLAYOUT_VERSION}\""
  exit 1
fi
if ! "${PNR_VENV_PIP}" install --quiet "klayout-tools==${KLT_VERSION}"; then
  echo "FATAL: failed to install klayout-tools==${KLT_VERSION} into ${PNR_VENV_DIR}."
  echo "  -> common causes: no network access to PyPI."
  echo "  -> re-run with the venv's own pip for a full traceback:"
  echo "       ${PNR_VENV_PIP} install \"klayout-tools==${KLT_VERSION}\""
  exit 1
fi
INSTALLED_PNR_KLT_VERSION="$("${PNR_VENV_PY}" -m klayout_tools.cli --version 2>/dev/null || true)"
INSTALLED_PNR_KLT_VERSION="${INSTALLED_PNR_KLT_VERSION#klt }"
echo "installed: klt ${INSTALLED_PNR_KLT_VERSION:-(version unknown)} (pinned klayout-tools==${KLT_VERSION}, deps satisfied)"
INSTALLED_PNR_KLAYOUT_VERSION="$("${PNR_VENV_PY}" -c 'import klayout; print(klayout.__version__)' 2>/dev/null || true)"
echo "installed: klayout ${INSTALLED_PNR_KLAYOUT_VERSION:-(version unknown)} (pinned klayout==${PNR_KLAYOUT_VERSION})"
echo "activate with: source ${PNR_VENV_DIR}/bin/activate  (for 'klt place-and-route' only)"

echo
echo "== toolchain check (iverilog / openroad) =="
# yosys is NOT probed here: step 3 provisions it into the venv at a pinned,
# digest-verified build. A host `yosys` on $PATH is not that build (issue
# #143), so "some yosys resolves" is not the property this check should
# report.
echo "  yosys:    ${VENV_DIR}/bin/yosys (pinned, verified in step 3)"
missing=()
if command -v iverilog >/dev/null 2>&1; then
  echo "  iverilog: $(iverilog -V 2>&1 | head -1)"
else
  missing+=("iverilog")
fi

# openroad: a native install on $PATH only. The upstream Docker fallback is not
# vendored here; a missing openroad is reported, not installed (host tools are
# provisioned outside this repo).
if command -v openroad >/dev/null 2>&1; then
  echo "  openroad: $(openroad -version 2>&1 | head -1) (native, on \$PATH)"
else
  missing+=("openroad")
fi

if [ "${#missing[@]}" -gt 0 ]; then
  echo
  echo "MISSING TOOLS: ${missing[*]}"
  for tool in "${missing[@]}"; do
    case "${tool}" in
      iverilog)
        echo "  - iverilog (Icarus Verilog): needed for 'klt functional-verification'."
        echo "    Install it with the system package manager (Debian/Ubuntu:"
        echo "    'apt-get install iverilog'; macOS: 'brew install icarus-verilog')."
        ;;
      openroad)
        echo "  - openroad: needed for 'klt place-and-route'. Put a native build on"
        echo "    \$PATH; see docs/environment.md."
        ;;
    esac
  done
  echo
  echo "This is non-fatal for this script: the pins above are provisioned and"
  echo "verified. Legs that need a missing tool cannot run until it is installed."
else
  echo "all of iverilog/yosys/openroad resolve (yosys from the pin above,"
  echo "  iverilog and openroad natively)."
fi

echo
if [ "${status}" -eq 0 ]; then
  echo "RESULT: environment provisioned (both venvs + klt + pinned yosys + sky130A)."
else
  echo "RESULT: environment provisioning incomplete -- see FATAL messages above."
fi
exit "${status}"
