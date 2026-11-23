# Promo video

`hold-on-promo.mp4` — 28.6 seconds, 1920×1080, 30 fps, animated typing plus a
synthesised ambient score.

Everything is generated from `render.py`; there are no screen recordings, no stock
footage and no browser in the loop. Frames are drawn with Pillow at native 1920×1080,
rendered by a pool of worker processes, written as high-quality JPEGs and encoded by
ffmpeg to H.264 with an AAC track built from `lavfi` oscillators. A full rebuild takes
about a minute on an 8-core machine.

## Regenerate

```bash
python docs/promo/render.py              # frames + audio + encode
python docs/promo/render.py --poster     # also write hold-on-poster.png
python docs/promo/render.py --poster-only
python docs/promo/render.py --skip-frames  # reuse docs/promo/frames/
```

Requirements: Python 3 with Pillow, `ffmpeg` on `PATH`, and the Windows fonts
`msyh.ttc` / `msyhbd.ttc` / `segoeuib.ttf` (Microsoft YaHei + Segoe UI).

Intermediate frames land in `docs/promo/frames/` (git-ignored). The poster is drawn at
t = 1.75 s.

The parent process splits the timeline into one range per CPU (up to 12) and starts
`render.py --worker START END` for each; every worker initialises the shared background
once and then renders its slice. That is why a rebuild is fast enough to iterate on
without thinking about it.

## Scenes

| Time | Scene |
| --- | --- |
| 0.0 – 3.2 | Logo, 按住再说 / Hold On |
| 3.2 – 9.6 | Typing a prompt, then a stray `Enter` sends half of it; retyping, then `Enter` pressed while reaching for a newline sends again |
| 9.6 – 14.4 | Hold Enter: the bar fills for 0.7 s and sends; releasing early cancels |
| 14.4 – 18.6 | Hold the send button: the ring fills; a quick tap does nothing |
| 18.6 – 23.6 | Settings → 按住再说: switches, styles, the duration slider — only the plugin's own page is listed |
| 23.6 – 28.6 | Outro: repo chip, MIT, where to find the page |

## Notes

- The typing effect reveals the draft character by character with a blinking caret, so
  the two failure modes read as real habits: hammering `Enter`, and reaching for a
  newline with the wrong key.
- The settings mock deliberately lists only 按住再说: the clip never names or shows
  other plugins' settings pages.
- Accent colour matches the composer (`#3964FE`); captions use the same grays as the
  plugin's settings page.
- The score is a four-oscillator pad with soft tremolo, five short ticks on the key
  moments, a limiter, and a long fade out — deliberately quiet so it can play under a
  voice-over or on loop in a README.
- Text is drawn with Microsoft YaHei for Chinese and Segoe UI for Latin, so the video
  keeps the app's own typographic feel.
