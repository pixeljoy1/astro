#!/bin/bash
# Duo-Band (OSC) narrowband pass: calibrate WITHOUT debayer, split Ha / OIII, stack each, align the two masters, clean background.
# Source folders are only READ. macOS bash 3.2 compatible.
# Usage: ./run_narrowband.sh --target IC1848_SoulNebula_ [--run] [--root DIR]     (default = dry run)
INCOMING="${DWARF_ROOT:-$HOME/DWARF}"   # one folder per target, each with LIGHTS_ and DARKS_
SIRIL="${SIRIL:-/Applications/Siril.app/Contents/MacOS/siril-cli}"
NCPU=$(sysctl -n hw.ncpu); MEMRATIO=0.9
HERE="$(cd "$(dirname "$0")" && pwd)"
DRY=1; NAME=""
while [ $# -gt 0 ]; do case "$1" in --run) DRY=0;; --target) NAME="$2"; shift;; --root) INCOMING="$2"; shift;; esac; shift; done
[ -z "$NAME" ] && { echo "need --target"; exit 1; }
T="$INCOMING/$NAME"; [ -d "$T/LIGHTS_" ] || { echo "no $T/LIGHTS_"; exit 1; }
mkdir -p "$HERE/logs" "$HERE/work" "$HERE/results"
RUNDATE=$(date +%F); TS=$(date +%Y%m%d-%H%M%S); LOG="$HERE/logs/narrowband-$TS.log"
say(){ echo "$*" | tee -a "$LOG"; }
cleanup_work(){ case "$1" in "$HERE"/work/?*) rm -rf "$1"; say "[$NAME]   temp work folder removed";; esac; }

LISTING=$(ls "$T/LIGHTS_" | grep -E '\.fits?$' | grep -vi stack | grep -vE '\([0-9]+\)_' | grep -E '_Duo-Band_')
N=$(echo "$LISTING" | grep -c .); [ "$N" -lt 5 ] && { say "[$NAME] only $N Duo-Band lights, nothing to do"; exit 1; }
SETS=$(echo "$LISTING" | sed -E 's/.*_([0-9]+s[0-9]+)_.*/\1/' | sort -u)
[ "$(echo "$SETS" | wc -l | tr -d ' ')" -ne 1 ] && { say "[$NAME] mixed exposure/gain ($SETS), not supported by the narrowband pass"; exit 1; }
G=$SETS; EXP=${G%s*}; GAIN=${G#*s}
D=$(ls "$T/DARKS_" 2>/dev/null | grep -E "dark_exp_${EXP}\.0+_gain_${GAIN}_" | head -1)
NRAW=$(ls "$T/DARKS_" 2>/dev/null | grep -cE "^raw_${EXP}s_${GAIN}_.*\.fits?$")
if [ -n "$D" ]; then DMSG="$D"; elif [ "$NRAW" -ge 2 ]; then DMSG="master built from $NRAW raw darks"; else DMSG="NONE (no dark)"; fi
RUNNAME=$(python3 "$HERE/make_run_info.py" name "$NAME" "$T/LIGHTS_"); OUT="$HERE/results/$RUNDATE/${NAME%_}/$RUNNAME/narrowband"
say "== Narrowband run $TS  target=$NAME dry=$DRY"
say "[$NAME] $N Duo-Band lights ($G), dark: $DMSG, flats/bias: not used"
say "[$NAME]   would write results/$RUNDATE/${NAME%_}/$RUNNAME/narrowband/"
[ $DRY -eq 1 ] && { say "DRY RUN: nothing done"; exit 0; }

W="$HERE/work/${NAME}_nb"; rm -rf "$W"; mkdir -p "$W/g" "$W/cal" "$W/x"
echo "$LISTING" | while read -r f; do ln -s "$T/LIGHTS_/$f" "$W/g/$f"; done
printf 'requires 1.2.0\nsetcpu %s\nsetmem %s\n' "$NCPU" "$MEMRATIO" > "$W/stage1.ssf"
DARKOPT=""
if [ -n "$D" ]; then ln -s "$T/DARKS_/$D" "$W/cal/dark.fits"; DARKOPT="-dark=../cal/dark.fits"
elif [ "$NRAW" -ge 2 ]; then mkdir -p "$W/rd"; ls "$T/DARKS_" | grep -E "^raw_${EXP}s_${GAIN}_.*\.fits?$" | while read -r f; do ln -s "$T/DARKS_/$f" "$W/rd/$f"; done
  printf 'cd rd\nconvert d -out=../dk\ncd ../dk\nstack d rej w 3 3 -nonorm -out=../cal/master_dark\ncd ..\n' >> "$W/stage1.ssf"; DARKOPT="-dark=../cal/master_dark"; fi
printf 'cd g\nconvert l -out=../c\ncd ../c\ncalibrate l %s -cfa -equalize_cfa\nseqextract_HaOIII pp_l -resample=ha\n' "$DARKOPT" >> "$W/stage1.ssf"
SL="$HERE/logs/$NAME-narrowband-$TS.siril.log"; T0=$SECONDS
caffeinate -i "$SIRIL" -d "$W" -s "$W/stage1.ssf" > "$SL" 2>&1 || { say "[$NAME]   CALIBRATE/EXTRACT FAILED, see $SL"; cleanup_work "$W"; exit 1; }
say "[$NAME]   calibrated + extracted Ha/OIII in $((SECONDS-T0))s"
cat > "$W/stage2.ssf" <<S
requires 1.2.0
setcpu $NCPU
setmem $MEMRATIO
cd c
register Ha_pp_l -2pass
seqapplyreg Ha_pp_l -framing=cog
stack r_Ha_pp_l rej w 3 3 -norm=addscale -output_norm -weight=noise -out=../Ha_raw
register OIII_pp_l -2pass
seqapplyreg OIII_pp_l -framing=cog
stack r_OIII_pp_l rej w 3 3 -norm=addscale -output_norm -weight=noise -out=../OIII_raw
S
caffeinate -i "$SIRIL" -d "$W" -s "$W/stage2.ssf" >> "$SL" 2>&1 && [ -f "$W/Ha_raw.fit" ] && [ -f "$W/OIII_raw.fit" ] || { say "[$NAME]   CHANNEL STACK FAILED, see $SL"; cleanup_work "$W"; exit 1; }
# stack messages in order: [master dark], Ha, OIII  (the dark stack only exists when it was built from raw darks)
NHA=$(grep -o '[0-9]* images have been stacked' "$SL" | tail -2 | sed -n 1p | awk '{print $1}'); NOI=$(grep -o '[0-9]* images have been stacked' "$SL" | tail -1 | awk '{print $1}')
say "[$NAME]   Ha stack: $NHA frames, OIII stack: $NOI frames"
# align the two masters to each other (Ha = reference), then clean backgrounds
cp "$W/Ha_raw.fit" "$W/x/a_Ha.fit"; cp "$W/OIII_raw.fit" "$W/x/b_OIII.fit"
cat > "$W/stage3.ssf" <<S
requires 1.2.0
setcpu $NCPU
cd x
convert xs -out=../xs
cd ../xs
register xs
load r_xs_00001
save ../Ha_linear
load r_xs_00002
save ../OIII_linear
cd ..
load Ha_linear
subsky -rbf -samples=15 -tolerance=1.0
save Ha_clean
load OIII_linear
subsky -rbf -samples=15 -tolerance=1.0
save OIII_clean
load Ha_clean
autostretch
savejpg preview_Ha 90
load OIII_clean
autostretch
savejpg preview_OIII 90
S
caffeinate -i "$SIRIL" -d "$W" -s "$W/stage3.ssf" >> "$SL" 2>&1 && [ -f "$W/Ha_clean.fit" ] && [ -f "$W/OIII_clean.fit" ] || { say "[$NAME]   ALIGN/CLEAN FAILED, see $SL"; cleanup_work "$W"; exit 1; }
grep -E "Total:.*registered" "$SL" | tail -1 | sed "s/^/[$NAME]   master alignment: /" | tee -a "$LOG"
mkdir -p "$OUT"; BASE="${RUNNAME}"
for f in Ha_linear OIII_linear Ha_clean OIII_clean; do cp "$W/$f.fit" "$OUT/${BASE}_$f.fit"; done
cp "$W/preview_Ha.jpg" "$W/preview_OIII.jpg" "$OUT/"
NARROWBAND=1 python3 "$HERE/make_run_info.py" info "$NAME" "$T/LIGHTS_" "$T/DARKS_" "$OUT" "${NHA:-0}" "$SL" "$TS" "$T"
cp "$SL" "$OUT/siril.log"; cp "$LOG" "$OUT/narrowband.log"; cp "$W/stage2.ssf" "$OUT/stage2_narrowband.ssf"; cp "$W/stage3.ssf" "$OUT/stage3_align_clean.ssf"
say "[$NAME]   narrowband OK, total $((SECONDS-T0))s -> results/$RUNDATE/${NAME%_}/$RUNNAME/narrowband/"
cleanup_work "$W"
