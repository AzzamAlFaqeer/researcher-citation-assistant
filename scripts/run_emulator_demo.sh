# Runs inside the emulator job once the emulator is booted.
# Usage: run_emulator_drive.sh PROFILE_NAME
#
# The emulator runs with -no-window, so integration_test's takeScreenshot
# (PixelCopy) has no backing surface and crashes the app. Instead the test
# prints "SHOTMARK:<name>" and waits; this script sees the marker in the
# drive log and takes the picture with `adb exec-out screencap -p`.
set -uo pipefail
profile="${1:?profile name}"
cd flutter_app
mkdir -p shots logs video
# Record only while the app is on screen (not the launcher/boot), in 2-minute
# segments. Starts at the first app focus, stops when focus is gone for 5 s.
PKG="com.azzam.citation_assistant"
focused() { adb shell dumpsys window 2>/dev/null | grep -a 'mCurrentFocus' | grep -q "$PKG"; }
rm -f logs/rec.stop
(
  until focused || [ -f logs/rec.stop ]; do sleep 1; done
  seg=0
  while [ ! -f logs/rec.stop ]; do
    adb shell screenrecord --bit-rate 6000000 --time-limit 120 /sdcard/seg$seg.mp4 &
    sr=$!
    miss=0
    while kill -0 $sr 2>/dev/null; do
      if focused; then miss=0; else miss=$((miss+1)); fi
      if [ $miss -ge 5 ] && [ $seg -ge 0 ] && [ -f logs/seen.focus ]; then touch logs/rec.stop; adb shell pkill -2 screenrecord || true; fi
      focused && touch logs/seen.focus
      sleep 1
    done
    wait $sr || true
    sleep 1
    adb pull /sdcard/seg$seg.mp4 video/ || true
    seg=$((seg+1))
  done
) > logs/rec.log 2>&1 &
rec_pid=$!
flutter drive \
  --driver=test_driver/integration_test.dart \
  --target=integration_test/screens_test.dart \
  --dart-define=PROFILE="$profile" \
  --dart-define=SCREENCAP=adb \
  --dart-define=API_BASE_URL=http://10.0.2.2:8000 \
  -d emulator-5554 > logs/drive.log 2>&1 &
drive_pid=$!

while kill -0 "$drive_pid" 2>/dev/null; do
  grep -ao 'SHOTMARK:[A-Za-z0-9._-]*' logs/drive.log | awk '!seen[$0]++' | while read -r mark; do
    name="${mark#SHOTMARK:}"
    if [ ! -s "shots/$name.png" ]; then
      adb exec-out screencap -p > "shots/$name.png" || true
      echo "captured $name ($(stat -c%s "shots/$name.png") bytes)"
    fi
  done
  sleep 0.3
done
wait "$drive_pid"
code=$?
touch logs/rec.stop; adb shell pkill -2 screenrecord || true; sleep 3; wait "$rec_pid" || true
# Last pass in case the final marker arrived just before the process ended.
grep -ao 'SHOTMARK:[A-Za-z0-9._-]*' logs/drive.log | awk '!seen[$0]++' | while read -r mark; do
  name="${mark#SHOTMARK:}"
  [ -s "shots/$name.png" ] || adb exec-out screencap -p > "shots/$name.png" || true
done
tail -n 40 logs/drive.log
echo '=== Flutter exception blocks (if any) ==='
grep -an -A40 'EXCEPTION CAUGHT' logs/drive.log | head -150 || true
ls -l shots || true
adb logcat -d > logs/logcat.txt 2>&1 || true
exit $code
