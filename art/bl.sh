#!/bin/sh
# Runs a script in the project Blender:  sh art/bl.sh art/make_props.py -- mug
exec "$(dirname "$0")/../tools/blender/blender-5.2.6-windows-x64/blender.exe" -b --factory-startup -t ${BL_THREADS:-6} --python "$@" 2>&1 | grep -v "^Fra:\|^Saved: \|^$\|INFO: \|^Blender 5\|Blender quit\|^Read prefs\|glTF"
