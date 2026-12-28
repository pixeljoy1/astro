#!/bin/bash
# SIRIL_GALAXY_PROCESS_: DWARF stacked-16 FITS -> ONE clean LINEAR 32-bit RGB FITS (Steps 1-4) for Astro Wizard. Source file is only READ.
# Usage: ./make_galaxy.sh <stacked-16.fits> <out dir> --cx X --cy Y --rx RX --ry RY [--angle DEG] [--despike 1 reduce diffraction spikes] [--no-colour 1 skip Step 4] [--poly N] [--uclip K, reject sky blocks K sigma above model; 1.5 for halo-filled frames] [--sos N denoise iterations, default 3] [--chroma SIGMA, default 6] [--crop "x y w h" instead of the header crop (own stacks)] [--trim "L T R B" extra px cut] [--name M33_Triangulum] [--keep] [--stretch 1 [--bg 0.10]] [--split-stars 1]
#   --cx/--cy/--rx/--ry  galaxy ellipse in TOP-DOWN pixel coords of the CROPPED image (kept out of the sky model); judge it on the Step 1 preview. M33 = 1728 985 330 520
#   default output = Step 4 (linear, colour balanced). Stretch the result by hand; the stretch and star steps below are optional.
#   --stretch 1      also run Step 5 (black point + linked autostretch, target background --bg)   --split-stars 1  Step 6 (StarNet2 + RL 5); needs --stretch
#   --keep           keep every Step file in <out dir>/steps/
# Output: <out dir>/<name>_linear_colour_RGB.fit (+ _preview.jpg, README.txt). macOS bash 3.2. Never touches Astro Wizard.
SIRIL="${SIRIL:-/Applications/Siril.app/Contents/MacOS/siril-cli}"
STARNET="$(command -v "${STARNET:-starnet2}")"   # set STARNET to your StarNet2 command line tool
HERE="$(cd "$(dirname "$0")" && pwd)"; SRC="$1"; OUT="$2"; shift 2
CX=; CY=; RX=; RY=; ANG=0; POLY=0; DESPIKE=0; NOCOL=0; UC=3; SOS=3; CSIG=6; CROP=; TL=0; TT=0; TR=0; TB=0; BG=0.10; NAME=target; KEEP=0; SPLIT=0; STRETCH=0
while [ $# -gt 0 ]; do case "$1" in --cx) CX="$2";; --cy) CY="$2";; --rx) RX="$2";; --ry) RY="$2";; --angle) ANG="$2";; --poly) POLY="$2";; --despike) DESPIKE="$2";; --no-colour) NOCOL="$2";; --uclip) UC="$2";; --sos) SOS="$2";; --chroma) CSIG="$2";; --crop) CROP="$2";; --trim) read TL TT TR TB <<< "$2";; --bg) BG="$2";; --name) NAME="$2";; --stretch) STRETCH="$2";; --split-stars) SPLIT="$2";; --keep) KEEP=1; shift; continue;; esac; shift 2; done
[ -f "$SRC" ] && [ -n "$OUT" ] && [ -n "$CX$CY$RX$RY" ] || { sed -n 2,9p "$0"; exit 1; }
W="$HERE/work/galaxy_$NAME"; rm -rf "$W"; mkdir -p "$W" "$OUT"; cp "$SRC" "$W/src.fit"; SUM_BEFORE=$(md5 -q "$SRC")
sir(){ "$SIRIL" -s "$W/$1" > "$W/$1.log" 2>&1; grep -i "^log: Error\|Script execution failed" "$W/$1.log" | grep -v "no suitable data" && { echo "Siril step failed: $1"; exit 1; }; return 0; }
read CRX CRY CRW CRH <<< "$(python3 - "$SRC" <<'P'
import sys,re
h=open(sys.argv[1],'rb').read(2880*6).decode('latin1'); g=lambda k:int(re.search(k+r'\s*=\s*(-?\d+)',h).group(1))
H=g('NAXIS2'); x0,y0,x1,y1=g('CRTL1X'),g('CRTL1Y'),g('CRTR1X'),g('CRBL1Y'); print(x0,H-(y1+1),x1-x0+1,y1-y0+1)
P
)"
[ -n "$CROP" ] && read CRX CRY CRW CRH <<< "$CROP"
CRX=$((CRX+TL)); CRY=$((CRY+TT)); CRW=$((CRW-TL-TR)); CRH=$((CRH-TT-TB))
echo "[1] trim to the telescope's valid area: x=$CRX y=$CRY ${CRW}x${CRH}"
printf 'requires 1.2.0\ncd %s\nload src\ncrop %s %s %s %s\nsave s1\n' "$W" "$CRX" "$CRY" "$CRW" "$CRH" > "$W/a.ssf"; sir a.ssf
if [ "$DESPIKE" = 1 ]; then echo "[1b] reduce diffraction spikes"; python3 "$HERE/despike.py" "$W/s1.fit" "$W/s1d.fit" || exit 1; cp "$W/s1d.fit" "$W/s1.fit"; fi
echo "[2] sky model subtract"; python3 "$HERE/bg_model.py" "$W/s1.fit" "$W/s2.fit" --model "$W/skymodel.fit" --cx "$CX" --cy "$CY" --rx "$RX" --ry "$RY" --angle "$ANG" --poly "$POLY" --uclip "$UC" --anchor "$([ "$UC" = 3 ] && echo 0 || echo 1)" --ped 0.003 --sigma 8 || exit 1
echo "[3] noise: denoise + colour-only smoothing"
printf 'requires 1.2.0\nsetcpu %s\ncd %s\nload s2\ndenoise -sos=%s -rho=0.2\nsave s3a\n' "$(sysctl -n hw.ncpu)" "$W" "$SOS" > "$W/b.ssf"; sir b.ssf
python3 "$HERE/nr_chroma.py" "$W/s3a.fit" "$W/s3.fit" --sigma "$CSIG" || exit 1
if [ "$NOCOL" = 1 ]; then echo "[4] colour balance SKIPPED (--no-colour)"; cp "$W/s3.fit" "$W/s4.fit"; FINAL=s4; LAST="Step 3 (linear, no colour balance)"; else echo "[4] colour balance"; python3 "$HERE/colour_cal.py" "$W/s3.fit" "$W/s4.fit" --ped 0.003 || exit 1; FINAL=s4; LAST="Step 4 (linear, colour balanced)"; fi
if [ "$STRETCH" = 1 ]; then
  echo "[5] OPTIONAL black point + linked stretch (bg $BG)"
  printf 'requires 1.2.0\ncd %s\nload s4\npm "max($s4$ - 0.0029, 0)"\nautostretch -linked -2.8 %s\nsave pre\nsavetif pre\n' "$W" "$BG" > "$W/c.ssf"; sir c.ssf; FINAL=pre; LAST="Step 5 (stretched)"
  if [ "$SPLIT" = 1 ]; then
    echo "[6] OPTIONAL stars: StarNet2, RL 5, screen blend"; [ -x "$STARNET" ] || { echo "StarNet2 not found"; exit 1; }
    ( cd "$W" && "$STARNET" --input pre.tif --output starless.tif -q ) > "$W/starnet.log" 2>&1 || { echo "StarNet2 failed"; exit 1; }
    printf 'requires 1.2.0\ncd %s\nload pre\nsave pre_f\nload starless\nsave starless_f\npm "max($pre_f$ - $starless_f$, 0)"\nsave stars_f\nmakepsf stars -sym\nrl -iters=5 -mul\nsave stars_sharp\npm "min(max(1 - (1-$starless_f$)*(1-$stars_sharp$), 0), 1)"\nsave final\n' "$W" > "$W/d.ssf"; sir d.ssf; FINAL=final; LAST="Step 6 (stars split)"
  fi
fi
F="$OUT/${NAME}_linear_colour_RGB.fit"; [ "$FINAL" = s4 ] || F="$OUT/${NAME}_${FINAL}_RGB.fit"; cp "$W/$FINAL.fit" "$F"
printf 'requires 1.2.0\ncd %s\nload %s\nautostretch -linked -2.8 0.10\nsavejpg prev 92\n' "$W" "$FINAL" > "$W/e.ssf"; sir e.ssf; cp "$W/prev.jpg" "$OUT/${NAME}_preview.jpg"
cat > "$OUT/README.txt" <<R
$NAME - single FITS for Astro Wizard (made $(date +%F), SIRIL_GALAXY_PROCESS, output of $LAST).
FILE $(basename "$F"): 3 channels, 32-bit float, same orientation as the DWARF stack. Sky is neutral and dark (pedestal 0.003); stars and galaxy untouched except for noise reduction.
Steps: valid-area crop, sky-model subtract, noise (Siril denoise + colour-only smoothing), average-star colour balance.
The preview jpg is only a linked auto-stretch for viewing. Stretch and finish it in Astro Wizard by hand.
R
[ $KEEP = 1 ] && { mkdir -p "$OUT/steps"; for s in s1 s1d s2 skymodel s3a s3 s4 pre starless_f stars_sharp final; do cp "$W/$s.fit" "$OUT/steps/$s.fit" 2>/dev/null; done; }
case "$W" in "$HERE"/work/?*) rm -rf "$W";; esac
[ "$(md5 -q "$SRC")" = "$SUM_BEFORE" ] && echo "source unchanged (checksum ok)"
echo "OK -> $F"
