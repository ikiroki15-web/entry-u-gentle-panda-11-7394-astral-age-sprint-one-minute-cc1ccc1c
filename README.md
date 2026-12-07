# entry-u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/ikiroki15-web/entry-u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/ikiroki15-web/entry-u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

**Astral Age** — a 60-second vertical pilot for an 80s New Age space-magic fantasy series. A hooded traveller crosses a chrome grid plain under a ringed planet, walks through a glowing sigil portal, raises a staff of light in a chrome temple, and returns to the portal as the series title appears. Every pixel and every note is generated procedurally by `generate_video.py` (PIL + numpy + ffmpeg): nebula skies, chrome geometry, glowing sigils, the traveller, and a synthesized synth-pad soundtrack. No borrowed footage, art, music, or characters.

## Files

- `video.mp4` — the rendered pilot (1080x1920, H.264 + AAC, 60 s)
- `keyframes.jpg` — the 8-still sheet the judge sees, made from `video.mp4` with the kit's exact ffmpeg commands
- `main.py` — the entrypoint: copies `keyframes.jpg` to `/output/entry.png` and prints its path
- `generate_video.py` — the program that made the video

## Run it

```sh
python3 generate_video.py
```

This re-renders all 1440 frames, synthesizes the audio, and writes `video.mp4` (1080x1920, 60 s). Requires Python 3 with Pillow and numpy, plus ffmpeg.

---

<sub>Entered on [make.fun](https://make.fun/?ref=roy-ah&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
