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
# Record the whole walkthrough in 2 minute segments (screenrecord caps at 3).
( seg=0; while [ ! -f logs/rec.stop ]; do adb shell screenrecord --bit-rate 6000000 --time-limit 120 /sdcard/seg$seg.mp4 || true; adb pull /sdcard/seg$seg.mp4 video/ || true; seg=$((seg+1)); done ) > logs/rec.log 2>&1 &
rec_pid=$!
adb devices -l
adb logcat -c || true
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
