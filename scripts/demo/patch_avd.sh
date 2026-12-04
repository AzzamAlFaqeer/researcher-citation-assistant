#!/usr/bin/env bash
# Soft keyboard on: the emulator profile has hw.keyboard=yes, which hides the IME.
for c in "$HOME"/.android/avd/*.avd/config.ini; do
  [ -f "$c" ] || continue
  sed -i '/^hw.keyboard=/d' "$c"
  echo 'hw.keyboard=no' >> "$c"
  echo "patched $c"; grep -n keyboard "$c"
done
exit 0
