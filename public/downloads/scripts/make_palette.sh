#!/bin/bash
# Pseudo-Hubble (Foraxx style) palette from the Ha + OIII masters made by run_narrowband.sh. Re-runnable; masters are only READ.
# Usage: ./make_palette.sh <narrowband dir> [--tag v1] [--bg 0.25] [--clip -2.8] [--sat 0.5] [--scnr 0.0] [--denoise 1] [--crop 24] [--mix 0.6] [--palette foraxx|hoo|gold] [--dncmd "denoise -sos=3 -rho=0.2"]
#   --bg    target background of each stretched channel (autostretch targetbg; lower = darker sky)
#   --clip  shadows clipping in sigma (autostretch)       --sat   saturation boost (satu amount)
#   --scnr  green-cast removal amount 0..1 (0 = off)      --denoise 1/0 denoise each linear channel first
#   --crop   pixels trimmed from every edge (hides the empty border left by aligning OIII to Ha)
#   --mix    (gold palette) share of Ha in the green channel: G = mix*Ha + (1-mix)*OIII
#   --palette gold   = R:Ha, G:mix*Ha+(1-mix)*OIII, B:OIII  (gold where Ha dominates, blue where OIII dominates)
#   --palette foraxx = R:Ha, G:dynamic Ha/OIII blend, B:OIII (gold + blue)    hoo = R:Ha, G:OIII, B:OIII (red + cyan)
SIRIL="${SIRIL:-/Applications/Siril.app/Contents/MacOS/siril-cli}"
HERE="$(cd "$(dirname "$0")" && pwd)"; NB="$1"; shift
[ -d "$NB" ] || { echo "need the narrowband folder"; exit 1; }
DNCMD=denoise; TAG=v1; BG=0.25; CLIP=-2.8; SAT=0.5; SCNR=0; DEN=1; PAL=foraxx; CROP=24; MIX=0.6
while [ $# -gt 0 ]; do case "$1" in --tag) TAG="$2";; --bg) BG="$2";; --clip) CLIP="$2";; --sat) SAT="$2";; --scnr) SCNR="$2";; --denoise) DEN="$2";; --palette) PAL="$2";; --crop) CROP="$2";; --dncmd) DNCMD="$2";; --mix) MIX="$2";; esac; shift 2; done
HA=$(ls "$NB"/*_Ha_clean.fit | head -1); OI=$(ls "$NB"/*_OIII_clean.fit | head -1); [ -f "$HA" ] && [ -f "$OI" ] || { echo "Ha_clean / OIII_clean not found in $NB"; exit 1; }
W="$HERE/work/palette_$TAG"; rm -rf "$W"; mkdir -p "$W"; cp "$HA" "$W/Ha_clean.fit"; cp "$OI" "$W/OIII_clean.fit"
OUT="$NB/palette_$TAG"; mkdir -p "$OUT"
DN=""; [ "$DEN" = 1 ] && DN="$DNCMD"
if [ "$PAL" = hoo ]; then GEXPR='$OIII_s$'; elif [ "$PAL" = gold ]; then GEXPR="\$Ha_s\$*$MIX + \$OIII_s\$*(1-$MIX)"; else GEXPR='($Ha_s$*$OIII_s$)^~($Ha_s$*$OIII_s$)*$Ha_s$ + ~(($Ha_s$*$OIII_s$)^~($Ha_s$*$OIII_s$))*$OIII_s$'; fi
SC=""; [ "$SCNR" != 0 ] && SC="rmgreen 0 $SCNR"
CR=""; if [ "$CROP" -gt 0 ]; then DIM=$(python3 - "$W/Ha_clean.fit" <<'P'
import sys,re
h=open(sys.argv[1],'rb').read(2880*3).decode('latin1'); g=lambda k:int(re.search(k+r'\s*=\s*(\d+)',h).group(1))
print(g('NAXIS1'),g('NAXIS2'))
P
); WW=${DIM% *}; HH=${DIM#* }; CR="crop $CROP $CROP $((WW-2*CROP)) $((HH-2*CROP))"; fi
cat > "$W/p.ssf" <<S
requires 1.2.0
setcpu $(sysctl -n hw.ncpu)
load Ha_clean
$DN
autostretch $CLIP $BG
save Ha_s
load OIII_clean
$DN
autostretch $CLIP $BG
save OIII_s
pm "$GEXPR"
save G
rgbcomp Ha_s G OIII_s -out=pal_rgb
load pal_rgb
$CR
$SC
satu $SAT
save palette
savetif palette
savejpg palette 92
S
caffeinate -i "$SIRIL" -d "$W" -s "$W/p.ssf" > "$W/p.log" 2>&1 || { echo "FAILED, see $W/p.log"; exit 1; }
cp "$W/palette.fit" "$OUT/palette_$TAG.fit"; cp "$W/palette.tif" "$OUT/palette_$TAG.tif"; cp "$W/palette.jpg" "$OUT/palette_$TAG.jpg"; cp "$W/p.ssf" "$OUT/palette_$TAG.ssf"
printf 'palette=%s bg=%s clip=%s sat=%s scnr=%s denoise=%s crop=%s mix=%s\nmade %s from:\n  %s\n  %s\nnote: Duo-Band has no SII, so this is a pseudo-Hubble blend, not true SHO.\n' "$PAL" "$BG" "$CLIP" "$SAT" "$SCNR" "$DEN" "$CROP" "$MIX" "$(date +%F\ %T)" "$(basename "$HA")" "$(basename "$OI")" > "$OUT/palette_$TAG.txt"
case "$W" in "$HERE"/work/?*) rm -rf "$W";; esac
echo "OK -> $OUT/palette_$TAG.{tif,jpg,fit}"
