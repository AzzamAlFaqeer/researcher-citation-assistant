#!/usr/bin/env bash
# Puts the paper where the Android file picker can see it, waits until MediaStore
# lists it (the picker reads MediaStore), then records the walkthrough.
set -uo pipefail
f=etls-2023-0110c.pdf
adb shell mkdir -p /sdcard/Download
adb push "$f" /sdcard/Download/"$f"
indexed=0
for i in $(seq 1 30); do
  adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/"$f" > /dev/null || true
  out=$(adb shell content query --uri content://media/external/file --projection _id:_display_name:_data --where "_display_name='$f'" 2>&1)
  echo "scan check $i: $out"
  if echo "$out" | grep -q "$f"; then indexed=1; break; fi
  sleep 2
done
echo "mediastore indexed=$indexed"
adb shell ls -l /sdcard/Download/
bash scripts/demo/record_and_drive.sh flutter_app/build/app/outputs/flutter-apk/app-debug.apk com.azzam.citation_assistant scripts/demo/steps_real.json demo-out
