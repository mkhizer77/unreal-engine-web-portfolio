#!/bin/zsh
# Review shots of the journey: shots.sh <folder under Saved/Shots> <list for -JourneyShots> [more editor arguments]
# The list is fractions of the route, or centimetres along it where a value is over 1.5.
cd "$(dirname "$0")/.." || exit 1
ED=~/UnrealEngine-5.9/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor
OUT="$PWD/Saved/Shots/$1"; LIST="$2"; shift 2
mkdir -p "$OUT"
"$ED" "$PWD/WebSpike.uproject" /Game/Gate/GateScene -game -featureleveles31 -windowed -ResX=1280 -ResY=720 \
  -JourneyShots="$LIST" -JourneyShotDir="$OUT" "$@" >/dev/null 2>&1 &
PID=$!
( sleep 400; kill -9 $PID 2>/dev/null ) &
WATCH=$!
wait $PID 2>/dev/null
kill $WATCH 2>/dev/null
for f in "$OUT"/*.png; do sips -s format jpeg -Z 1100 "$f" --out "${f%.png}.jpg" >/dev/null 2>&1; done
ls "$OUT"
