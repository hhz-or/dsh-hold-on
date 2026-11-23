# Promo video

`hold-on-promo.mp4` — 27 seconds, 1920×1080, 30 fps, silent-friendly captions plus a
synthesised ambient score.

Everything is generated from `render.py`; there are no screen recordings, no stock
footage and no browser in the loop. Each frame is drawn with Pillow at 2× supersampling
and downscaled to 1080p, then ffmpeg encodes H.264 (crf 21, `+faststart`) with an AAC
track built from `lavfi` oscillators.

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

## Scenes

| Time | Scene |
| --- | --- |
| 0.0 – 3.2 | Logo, 按住再说 / Hold On |
| 3.2 – 7.6 | The problem: a stray Enter sends a half-written prompt |
| 7.6 – 12.4 | Hold Enter: the bar fills for 0.7 s and sends; releasing early cancels |
| 12.4 – 16.6 | Hold the send button: the ring fills; a quick tap does nothing |
| 16.6 – 21.6 | Settings → 按住再说: switches, styles, the duration slider |
| 21.6 – 26.4 | Outro: repo chip, MIT, where to find the page |

## Notes

- Accent colour matches the composer (`#3964FE`), captions use the same tokens as the
  plugin's settings page.
- The score is a four-oscillator pad with soft tremolo, four short ticks on the key
  moments, a limiter, and a long fade out — deliberately quiet so it can play under a
  voice-over or on loop in a README.
- Text is drawn with Microsoft YaHei for Chinese and Segoe UI for Latin, so the video
  keeps the app's own typographic feel.
