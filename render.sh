#!/bin/bash
# render.sh FILM.blend OUT.mp4 [pifilm options] [-- export options, such as --fps 60 or --frames 1 100]
# The whole job: several Blenders read pieces of the film (one processor core each) while the graphics chip already draws.
D=$(cd "$(dirname "$0")" && pwd); B=${BLENDER:-blender}; [ -x "$HOME/render/blender.sh" ] && B=$HOME/render/blender.sh
I=$1; O=$2; shift 2; P=(); while [ $# -gt 0 ] && [ "$1" != -- ]; do P+=("$1"); shift; done; [ "$1" = -- ] && shift; n=${HELPERS:-1}; T=$(mktemp -d); trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$T"' EXIT; a=$(date +%s.%N)
for h in $(seq 0 $((n-1))); do ( nice -n 5 "$B" -b "$I" -t 1 --factory-startup -P "$D/export.py" -- "$T" --pieces $h/$n/${PIECE:-32} "$@" > "$T/$h.log" 2>&1; touch "$T/$h.done" ) & done
{ k=0; while :; do until [ -s "$T/$k.pf" ]; do [ "$(ls "$T"/*.done 2>/dev/null | wc -l)" = $n ] && [ ! -s "$T/$k.pf" ] && break 2; sleep .05; done; "$D/pifilm" "$T/$k.pf" - "${P[@]}" 2>>"$T/draw.log" || break; rm "$T/$k.pf"; k=$((k+1)); done; [ $k -gt 0 ] || { grep -h -E "Error|line [0-9]" "$T"/*.log | grep -v "Not freed" | head -5 >&2; echo "Blender could not read this film" >&2; }; } | "$D/pifilm" -encode "$O"
grep -h "^PIFILM note" "$T"/*.log | sort -u; [ -n "$V" ] && cat "$T/draw.log" && grep -h "^PIFILM [0-9]" "$T"/*.log; echo "everything together: $(awk -v a="$a" -v b="$(date +%s.%N)" 'BEGIN{printf "%.1f",b-a}') seconds"
