#!/usr/bin/env bash
# Puts the paper where the Android file picker can see it, then records the walkthrough.
set -uo pipefail
adb shell mkdir -p /sdcard/Download
adb push etls-2023-0110c.pdf /sdcard/Download/etls-2023-0110c.pdf
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/etls-2023-0110c.pdf || true
bash scripts/demo/record_and_drive.sh flutter_app/build/app/outputs/flutter-apk/app-debug.apk com.azzam.citation_assistant scripts/demo/steps_real.json demo-out
