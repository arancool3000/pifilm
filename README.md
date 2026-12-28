# pifilm: Blender animations, drawn by the graphics chip of a Raspberry Pi 5

Blender's fast renderer (EEVEE) does not run on a Raspberry Pi's graphics chip, so a Pi normally has to use the slow one, on its four processor cores. pifilm lets Blender read the film and then draws every frame on the graphics chip itself.

**A real film: the KindleHub intro, 302 frames, 1920x1080, from the .blend file to the finished MP4**

| | Seconds |
|---|---|
| 🏆 **Raspberry Pi 500+, pifilm** | **71** |
| MacBook Air M5, Blender EEVEE, everything on low (4 samples, no floor reflections) | 77 |
| MacBook Air M5, Blender EEVEE, 8 samples, no ray tracing, no floor reflections | 135 |
| MacBook Air M5, Blender EEVEE, as the film was made (24 samples, ray tracing) | 506 |

The same film at **1080p and 60 frames a second** (753 frames) takes the Pi **156 seconds**. Blender's own processor renderer (Cycles, 32 samples) needs about 3 and a half minutes on the same Pi for **one** frame.

![The Mac's frames above, the Pi's below](pictures/intro.jpg)

*Top: Blender on the M5, as the film was made. Bottom: pifilm on the Pi.*

## Read this before you quote it

- **The pictures are close, not the same.** pifilm is a different renderer. Reflections in the floor, soft shadows, haze, glow, motion blur and depth of field are there, but it takes short cuts that Blender does not.
- **The M5 is a far stronger computer.** With a renderer made like this one it would win easily. This is a win for a program made for one job.
- **It depends on the film.** In a simple scene (a monkey, a ball and a cube, 60 frames) the Pi needs 7.6 seconds. The M5 needs 54 with Blender's normal settings, but only 6 with everything on low.
- Measured in December 2026 with Blender 5.1.2 on the Mac and 5.0.1 on the Pi (Ubuntu 26.04). No overclock, no extra hardware.

## Use it

```sh
sudo apt install gcc libegl-dev libgles-dev libavformat-dev libavcodec-dev libavutil-dev blender
git clone https://github.com/arancool3000/pifilm && cd pifilm && ./build.sh
./render.sh film.blend film.mp4 -- --fps 60
```

Everything after `--` is for the reading part: `--fps 60`, `--frames 1 100`, `--size 1920 1080`. Before it, for the drawing part: `-s 8` (more moments in every frame, smoother and slower), `-shadows 0` to `3`, `-crf 17` (video quality).

**What it can draw:** meshes, text, curves, instances, Principled materials with plain colours or one picture, area lights, sun, lamps and spots, glowing panels, sky colours, one box of haze, one shiny flat floor, bloom, streaks and lens distortion, and Blender's own colour look (AgX, Filmic...).

**What it cannot:** real glass, hair, smoke and fire, bump maps, patterns made of nodes (it uses their average colour), mirrors that are not a flat floor, and light that bounces from one thing to another. Realistic scenes look rougher than in Blender. Blender 5.0 and 5.1 are tested, older ones are not.

## How it is fast

1. **Lighting once, moments many times.** Motion blur needs up to 18 pictures for one frame. pifilm lights the scene once, in the middle of the frame, and every other picture finds its colours there, following each surface as it moves.
2. **Lighting at half size** where a surface is smooth, full size at the edges.
3. **Fewer triangles** for things that are small on the screen, and one stored shape for everything that differs only in size.
4. **Blurry pictures are drawn smaller.** Nobody can see it once 18 of them are added up.
5. **Area lights in one step** with linearly transformed cosines (Heitz, Dupuy, Hill and Neubelt, 2016), so that they need no noisy samples.
6. **Blender reads ahead** on one core while the graphics chip already draws.

Files: `export.py` runs inside Blender, `pifilm.c` and `shaders.h` draw, `render.sh` does the whole job.

MIT licence. `ltc.bin` has its own, see `LICENSE` and `LICENSE-ltc.txt`. Made with the help of Claude (Anthropic). Not connected with Blender, Raspberry Pi Ltd or Apple.
