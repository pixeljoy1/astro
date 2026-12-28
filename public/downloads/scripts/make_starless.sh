#!/bin/bash
# Starless re-composite of a palette image: StarNet2 removes the stars, the nebula is boosted on its own, then the stars are added back smaller.
# Reads palette_<from>/palette_<from>.tif made by make_palette.sh; nothing is overwritten.
# Usage: ./make_starless.sh <narrowband dir> [--from v3] [--tag s1] [--mid 0.35] [--sat 1.6] [--clahe 0] [--stars 0.6] [--denoise 1] [--chroma 4]
#   --mid    midtones balance for the nebula boost (mtf; lower = brighter, 0.5 = no change)
#   --sat    extra saturation on the starless nebula     --clahe  local-contrast clip limit (0 = off, e.g. 2.0)
#   --denoise 1 = NL-Bayes denoise on the boosted nebula (removes the colour grain the boost brings up), 0 = off
#   --chroma sigma of colour-only smoothing (LRGB): keeps the sharp luminance, blurs just the colour noise. 0 = off, 4 = good balance, 8 = very smooth but muted
#   --stars  strength of the stars when added back (1.0 = as they were, lower = smaller/calmer)
SIRIL="${SIRIL:-/Applications/Siril.app/Contents/MacOS/siril-cli}"
STARNET="$(command -v "${STARNET:-starnet2}")"   # set STARNET to your StarNet2 command line tool
HERE="$(cd "$(dirname "$0")" && pwd)"; NB="$1"; shift
DNCMD=denoise; FROM=v3; TAG=s1; MID=0.35; SAT=1.6; CLAHE=0; STARS=0.6; DEN=1; CHROMA=0
while [ $# -gt 0 ]; do case "$1" in --from) FROM="$2";; --tag) TAG="$2";; --mid) MID="$2";; --sat) SAT="$2";; --clahe) CLAHE="$2";; --stars) STARS="$2";; --denoise) DEN="$2";; --chroma) CHROMA="$2";; --dncmd) DNCMD="$2";; esac; shift 2; done
SRC="$NB/palette_$FROM/palette_$FROM.tif"; [ -f "$SRC" ] || { echo "missing $SRC"; exit 1; }; [ -x "$STARNET" ] || { echo "StarNet2 not found at $STARNET"; exit 1; }
W="$HERE/work/starless_$TAG"; rm -rf "$W"; mkdir -p "$W"; OUT="$NB/starless_$TAG"; mkdir -p "$OUT"
cp "$SRC" "$W/pre.tif"
( cd "$W" && "$STARNET" --input pre.tif --output starless.tif -q ) > "$W/starnet.log" 2>&1 || { echo "StarNet2 FAILED, see $W/starnet.log"; cat "$W/starnet.log" | tail -5; exit 1; }
CL=""; [ "$CLAHE" != 0 ] && CL="clahe $CLAHE 8"
DN=""; [ "$DEN" = 1 ] && DN="$DNCMD"
CH=""; [ "$CHROMA" != 0 ] && CH="save sb_pre
split r g b
pm \"0.299*\$r\$ + 0.587*\$g\$ + 0.114*\$b\$\"
save Lum
load sb_pre
gauss $CHROMA
save sb_blur
rgbcomp -lum=Lum sb_blur -out=sb_lrgb
load sb_lrgb"
cat > "$W/s.ssf" <<S
requires 1.2.0
setcpu $(sysctl -n hw.ncpu)
load pre
save pre_f
load starless
save starless_f
pm "\$pre_f\$ - \$starless_f\$"
save stars_f
load starless_f
mtf 0 $MID 1
$DN
$CH
$CL
satu $SAT
save starless_boost
savetif starless_boost
savejpg starless_boost 92
pm "\$starless_boost\$ + \$stars_f\$*$STARS"
save final
savetif final
savejpg final 92
S
caffeinate -i "$SIRIL" -d "$W" -s "$W/s.ssf" > "$W/s.log" 2>&1 || { echo "FAILED, see $W/s.log"; exit 1; }
cp "$W/starless.tif" "$OUT/starless_noboost_$TAG.tif"; cp "$W/starless_boost.tif" "$OUT/starless_nebula_$TAG.tif"; cp "$W/starless_boost.fit" "$OUT/starless_nebula_$TAG.fit"; cp "$W/starless_boost.jpg" "$OUT/starless_nebula_$TAG.jpg"
cp "$W/final.tif" "$OUT/final_$TAG.tif"; cp "$W/final.jpg" "$OUT/final_$TAG.jpg"; cp "$W/final.fit" "$OUT/final_$TAG.fit"; cp "$W/stars_f.fit" "$OUT/stars_only_$TAG.fit"
printf 'from=palette_%s mid=%s sat=%s clahe=%s stars=%s denoise=%s chroma=%s\nmade %s with StarNet2 (starless) + Siril\n' "$FROM" "$MID" "$SAT" "$CLAHE" "$STARS" "$DEN" "$CHROMA" "$(date +%F\ %T)" > "$OUT/starless_$TAG.txt"
case "$W" in "$HERE"/work/?*) rm -rf "$W";; esac
echo "OK -> $OUT"
