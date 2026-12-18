#!/bin/sh
# Packt modul/quelle zu modul/SF-Bridge.sfm (ein ZIP mit MANIFEST zuerst). Aufruf: sh modul/bauen.sh
set -eu
cd "$(dirname "$0")/quelle"
ziel=../SF-Bridge.sfm
rm -f "$ziel"
zip -X -q "$ziel" META-INF/MANIFEST.MF module-descriptor.xml
cd ..
shasum -a 256 SF-Bridge.sfm
