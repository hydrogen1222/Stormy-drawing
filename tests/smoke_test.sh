#!/usr/bin/env sh
# Smoke test for install.sh and the plotting skill. Uses only temporary folders.
#   sh tests/smoke_test.sh
# Set PUBSTYLE_ALLOW_STANDIN=1 on machines without Arial (draft font for the test).
set -eu

REPO="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
fail() { printf 'FAIL: %s\n' "$*"; exit 1; }
ok() { printf 'PASS: %s\n' "$*"; }

# 1. fresh project, all harnesses
P="$TMP/fresh"; mkdir -p "$P"
(cd "$P" && sh "$REPO/install.sh" >/dev/null)
[ -f "$P/.agents/skills/plotting/SKILL.md" ] || fail "fresh: skill not copied"
[ -L "$P/.claude/skills" ] && [ -f "$P/.claude/skills/plotting/SKILL.md" ] || fail "fresh: claude alias"
[ -f "$P/.qwen/skills/plotting/SKILL.md" ] || fail "fresh: qwen alias"
ok "fresh project install"

# 2. running again without --force changes nothing and does not fail
(cd "$P" && sh "$REPO/install.sh" | grep -q "skip:") || fail "rerun should skip"
ok "rerun skips existing install"

# 3. AI-Computational-Chemist-like layout: .claude/skills already links to .agents/skills
P="$TMP/aicc"; mkdir -p "$P/.agents/skills/vasp" "$P/.claude"
ln -s ../.agents/skills "$P/.claude/skills"
printf 'collection rules\n' > "$TMP/collection_AGENTS.md"
ln -s "$TMP/collection_AGENTS.md" "$P/AGENTS.md"
(cd "$P" && sh "$REPO/install.sh" --agents-md >/dev/null)
[ -f "$P/.claude/skills/plotting/SKILL.md" ] || fail "aicc: plotting not visible via existing link"
[ -d "$P/.agents/skills/vasp" ] || fail "aicc: existing skill touched"
grep -q Stormy-drawing "$TMP/collection_AGENTS.md" && fail "aicc: symlinked AGENTS.md was edited"
ok "side-by-side with an AI-Computational-Chemist layout"

# 4. existing real .claude/skills folder gets its own link
P="$TMP/realdir"; mkdir -p "$P/.claude/skills/other"
(cd "$P" && sh "$REPO/install.sh" --harness claude --agents-md >/dev/null)
[ -L "$P/.claude/skills/plotting" ] && [ -f "$P/.claude/skills/plotting/SKILL.md" ] || fail "realdir: link"
grep -q Stormy-drawing "$P/AGENTS.md" || fail "realdir: AGENTS.md note missing"
ok "existing harness folder and AGENTS.md note"

# 5. --global with a fake HOME, link mode
H="$TMP/home"; mkdir -p "$H"
HOME="$H" CODEX_HOME= sh "$REPO/install.sh" --global --harness claude,codex,agy --mode link >/dev/null
[ -L "$H/.claude/skills/plotting" ] && [ -f "$H/.codex/skills/plotting/SKILL.md" ] || fail "global link"
[ -f "$H/.gemini/config/skills/plotting/SKILL.md" ] || fail "global agy"
ok "global install, link mode"

# 6. --target and --dry-run
sh "$REPO/install.sh" --target "$TMP/custom" >/dev/null
[ -f "$TMP/custom/plotting/SKILL.md" ] || fail "target"
P="$TMP/dry"; mkdir -p "$P"
(cd "$P" && sh "$REPO/install.sh" --dry-run >/dev/null)
[ -z "$(ls -A "$P")" ] || fail "dry-run changed files"
ok "--target and --dry-run"

# 7. the installed skill works: new figure folder + all demo figure types
P="$TMP/fresh"
python3 "$P/.agents/skills/plotting/scripts/init_figure.py" "$P" Test_figure >/dev/null
[ -f "$P/figures/_src/01_Test_figure/plot.py" ] && [ -d "$P/figures/_src/01_Test_figure/data" ] \
  && [ -f "$P/figures/_src/_style/pubstyle.py" ] || fail "init_figure"
python3 "$P/.agents/skills/plotting/examples/demo_all_types.py" "$TMP/demo" > "$TMP/demo.log" 2>&1 \
  || { cat "$TMP/demo.log"; fail "demo_all_types"; }
grep -q "FAIL" "$TMP/demo.log" && { cat "$TMP/demo.log"; fail "a demo figure failed its checks"; }
for mode in normal soft; do
  [ "$(find "$TMP/demo/$mode" -name '*.pdf' | wc -l)" -eq 13 ] || fail "expected 13 $mode demo figures"
  [ "$(find "$TMP/demo/$mode" -name '*.tif' | wc -l)" -eq 13 ] || fail "expected 13 $mode TIFF files"
done
python3 -c "
import sys, glob
from PIL import Image
for f in glob.glob(sys.argv[1] + '/*/*/*.tif'):
    im = Image.open(f)
    assert im.mode == 'RGB' and im.info.get('compression') == 'tiff_lzw', f
    assert round(im.info['dpi'][0]) == 1200, f
" "$TMP/demo" || fail "TIFF files are not RGB, LZW, 1200 dpi"
python3 "$P/.agents/skills/plotting/examples/demo_parts.py" "$TMP/demo_parts" > "$TMP/demo_parts.log" 2>&1 \
  || { cat "$TMP/demo_parts.log"; fail "demo_parts"; }
grep -q "FAIL" "$TMP/demo_parts.log" && { cat "$TMP/demo_parts.log"; fail "a demo part failed its checks"; }
for mode in normal soft; do
  # one PDF in every part folder (the number of parts grows as parts are added)
  nparts=$(find "$TMP/demo_parts/$mode" -mindepth 1 -maxdepth 1 -type d | wc -l)
  [ "$nparts" -ge 15 ] && [ "$(find "$TMP/demo_parts/$mode" -name '*.pdf' | wc -l)" -eq "$nparts" ] \
    || fail "expected one PDF in each of the $mode part folders (at least 15)"
done
[ ! -e "$P/.agents/skills/plotting/scripts/colors.json" ] || fail "a demo wrote colors.json into the skill"
ok "init_figure, thirteen demo figures and every demo part in both colour modes"

# 7a. the newer figure types, and a whole project that ends in a composite figure
python3 "$P/.agents/skills/plotting/examples/demo_new_types.py" "$TMP/demo_new" > "$TMP/demo_new.log" 2>&1 \
  || { cat "$TMP/demo_new.log"; fail "demo_new_types"; }
grep -q "FAIL" "$TMP/demo_new.log" && { cat "$TMP/demo_new.log"; fail "a new figure type failed its checks"; }
ok "MSD, parity, DOS from CP2K and Multiwfn, voltage, EOS and schematics"
if python3 -c "import ase, scipy" 2>/dev/null; then
  python3 "$P/.agents/skills/plotting/examples/demo_project.py" "$TMP/demo_project" > "$TMP/demo_project.log" 2>&1 \
    || { cat "$TMP/demo_project.log"; fail "demo_project"; }
  grep -q "FAIL" "$TMP/demo_project.log" && { cat "$TMP/demo_project.log"; fail "a figure of the demo project failed its checks"; }
  for f in Fig1_normal.png Fig1_soft.pdf 01_LPSC_structure_soft.png; do
    [ -f "$TMP/demo_project/figures/$f" ] || fail "demo project: $f is missing"
  done
  ok "a project with six figures and a composite of them"
else
  printf 'SKIP: demo project (pip install ase scipy to test it)\n'
fi

# 7b. diagrams (Typst + fletcher), when the typst package is installed
if python3 -c "import typst" 2>/dev/null; then
  python3 "$P/.agents/skills/plotting/scripts/init_figure.py" "$P" Test_diagram --diagram >/dev/null \
    && [ -f "$P/figures/_src/02_Test_diagram/diagram.typ" ] || fail "init_figure --diagram"
  python3 "$P/.agents/skills/plotting/examples/demo_diagrams.py" "$TMP/demo_dia" > "$TMP/demo_dia.log" 2>&1 \
    || { cat "$TMP/demo_dia.log"; fail "demo_diagrams"; }
  [ "$(find "$TMP/demo_dia/diagrams" -maxdepth 1 -name '*.png' | wc -l)" -eq 6 ] || fail "expected 3 diagrams x 2 modes"
  ok "init_figure --diagram and the three example diagrams"
else
  printf 'SKIP: diagrams (pip install typst to test them)\n'
fi

# 8. an outdated project style copy is replaced and archived
printf '# old copy without STYLE_VERSION\n' > "$P/figures/_src/_style/pubstyle.py"
python3 "$P/.agents/skills/plotting/scripts/init_figure.py" --update "$P" | grep -q UPDATED || fail "update-style"
grep -q '^STYLE_VERSION' "$P/figures/_src/_style/pubstyle.py" || fail "update-style: not replaced"
ls "$P/figures/_src/_old/"_style_*/pubstyle.py >/dev/null 2>&1 || fail "update: old copy not kept"
python3 "$P/.agents/skills/plotting/scripts/init_figure.py" --update "$P" | grep -q "up to date" || fail "update-style rerun"
ok "--update replaces an old style copy and keeps it"

# 9. reading VASP files, the style checker, edge cases, SVG fonts, init_figure and the template
python3 "$REPO/tests/test_pubstyle.py" > "$TMP/pytests.log" 2>&1 \
  || { cat "$TMP/pytests.log"; fail "tests/test_pubstyle.py"; }
ok "tests/test_pubstyle.py ($(grep -c '^PASS' "$TMP/pytests.log") checks)"

printf 'smoke test: all passed\n'
