#!/usr/bin/env bash
# draw.sh - one-shot wrapper: generate the SVG, then optionally render a PNG.
#
# Usage:
#   ./scripts/draw.sh --from-md examples/case1-community-single-row/structure.md \
#                     --root "Some System" -o out/fig.svg
#   ./scripts/draw.sh examples/case2-library-single-row/spec.json -o out/fig.svg --latin-upright
#
# All arguments are forwarded verbatim to gen_module_tree.py, so every flag in
# README.md works here too. PNG rendering is attempted only if node + resvg exist;
# otherwise it is skipped silently (the SVG is the real deliverable).

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-python3}"

if ! command -v "$PY" >/dev/null 2>&1; then
  echo "error: python interpreter '$PY' not found. Set PYTHON=python or PYTHON=python3." >&2
  exit 2
fi

export PYTHONIOENCODING=utf-8

echo "== generate SVG =="
"$PY" "$HERE/gen_module_tree.py" "$@" || exit $?

# optional PNG
if command -v node >/dev/null 2>&1; then
  OUT=""
  prev=""
  for a in "$@"; do
    if [ "$prev" = "-o" ]; then OUT="$a"; fi
    prev="$a"
  done
  if [ -n "$OUT" ]; then
    echo "== render PNG (optional) =="
    # Do NOT cd into $HERE first: -o is usually a path relative to the caller's
    # working directory, and render_svg2png.js resolves it from cwd. Changing the
    # directory here made every relative -o silently fail to render.
    node "$HERE/render_svg2png.js" "$OUT" || echo "note: PNG skipped"
  fi
else
  echo "== node not found, PNG skipped (SVG is enough) =="
fi
