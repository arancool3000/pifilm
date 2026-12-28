#!/bin/sh
# build.sh - makes ./pifilm here. Installs nothing.
# Needs: sudo apt install gcc libegl-dev libgles-dev libavformat-dev libavcodec-dev libavutil-dev blender
cd "$(dirname "$0")" && gcc -O3 -march=native -Wno-misleading-indentation pifilm.c -o pifilm -lEGL -lGLESv2 -lavformat -lavcodec -lavutil -lpthread -lm && echo "built. Try:  ./render.sh film.blend film.mp4 -- --fps 60"
