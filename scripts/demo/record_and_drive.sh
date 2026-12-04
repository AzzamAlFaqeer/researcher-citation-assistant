#!/usr/bin/env bash
# usage: record_and_drive.sh APK PACKAGE STEPS_JSON OUT_DIR
# Installs the APK, records the screen in 2-minute segments while the driver
# walks the app, then pulls the segments into OUT_DIR.
set -uo pipefail
apk="$1"; pkg="$2"; steps="$3"; out="$4"
mkdir -p "$out"
export APP_PKG="$pkg" DEMO_OUT="$out"
adb install -r "$apk"
adb shell settings put system show_touches 1 || true
adb shell settings put global window_animation_scale 0.5 || true
adb shell settings put global transition_animation_scale 0.5 || true
adb shell settings put global animator_duration_scale 1 || true
adb shell "settings put secure long_press_timeout 400" || true
adb shell pm grant "$pkg" android.permission.POST_NOTIFICATIONS || true
adb shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1
sleep 8
( seg=0; while [ ! -f /tmp/rec.stop ]; do
    adb shell screenrecord --size 720x1280 --bit-rate 3000000 --time-limit 120 /sdcard/seg$seg.mp4 || true
    adb pull /sdcard/seg$seg.mp4 "$out/" || true
    seg=$((seg+1))
  done ) > "$out/rec.log" 2>&1 &
rec_pid=$!
sleep 3
python3 "$(dirname "$0")/adb_drive.py" "$steps" | tee "$out/drive.log"
sleep 3
touch /tmp/rec.stop
adb shell pkill -2 screenrecord || true
sleep 4
wait "$rec_pid" || true
adb logcat -d > "$out/logcat.txt" 2>&1 || true
ls -l "$out"
