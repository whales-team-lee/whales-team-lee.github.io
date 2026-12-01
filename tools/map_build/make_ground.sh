#!/bin/zsh
# 메인 맵 다시 만들기: build_map.py → render.html(헤드리스 크롬으로 찍기) → ground.jpg(낮) · ground_night.jpg(밤)
# 미리보기 서버(127.0.0.1:8123, 저장소 폴더)가 켜져 있어야 한다.
set -e
cd "$(dirname "$0")"
python3 -I build_map.py
TMP=$(mktemp -d)
read W H < <(python3 -c "import json;l=json.load(open('out/layout.json'));print(l['W'],l['H'])")
for N in 0 1; do
  OUT=../../ground.jpg; [ $N = 1 ] && OUT=../../ground_night.jpg
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
    --force-device-scale-factor=1 --window-size=$W,$H --virtual-time-budget=60000 --user-data-dir=$TMP/ch$N \
    --screenshot=$TMP/g$N.png "http://127.0.0.1:8123/tools/map_build/render.html?night=$N" 2>/dev/null
  sips -s format jpeg -s formatOptions 68 $TMP/g$N.png --out $OUT >/dev/null
  ls -la $OUT
done
rm -rf $TMP
