# Promo video

Two 28.6-second cuts, 1920×1080, 30 fps:

| Cut | Video | Poster | Page |
| --- | --- | --- | --- |
| Chinese | [`hold-on-promo.mp4`](hold-on-promo.mp4) | [`hold-on-poster.png`](hold-on-poster.png) | `web/index.html` |
| English | [`hold-on-promo-en.mp4`](hold-on-promo-en.mp4) | [`hold-on-poster-en.png`](hold-on-poster-en.png) | `web/index.html?lang=en` |

Both show animated typing, a stray `Enter`, a mistaken newline, hold-to-send on
the keyboard and the button, hold-to-stop, and the plugin's page inside the DSH
Settings dialog.

The animation is a web page. [`web/index.html`](web/index.html) draws every frame
on a 1080p canvas with the 2D API; open it in a browser to watch the loop live, and
add `?lang=en` for the English cut. All on-screen copy lives in one `STRINGS`
dictionary in that file — every word, caption and mock-UI label has a `zh` and an
`en` entry.

To record it, [`web/render.mjs`](web/render.mjs) launches headless Edge (or Chrome),
seeks the page to each frame over the DevTools protocol, captures a JPEG screenshot,
and pipes the frames straight into ffmpeg's stdin as a Motion-JPEG stream — H.264 via
`h264_qsv` (Intel Quick Sync) when the encoder starts, otherwise `libx264`. Nothing
is written to disk between the frames and the encoder. No npm packages, no Python,
no screen recording.

The soundtrack is synthesised by [`web/score.mjs`](web/score.mjs): four detuned sine
pads with slow tremolo, typing ticks timed to the picture, key thocks, send whooshes,
a cancel sweep and an outro chime, written as a 48 kHz stereo WAV. Both cuts share it.

## Regenerate

```bash
node docs/promo/web/render.mjs               # Chinese cut: frames + score + encode
node docs/promo/web/render.mjs --lang en     # English cut
node docs/promo/web/render.mjs --poster-only # just the poster (add --lang en for English)
```

A full rebuild takes about 1.5 minutes and needs almost no free disk space. The poster
is captured at t = 1.75 s. `--skip-frames` still works for a legacy `docs/promo/frames/`
directory (or `frames-en/` for the English cut), but the default render no longer
creates those files.

Requirements: Node 22+ (global `fetch` and `WebSocket`), Edge or Chrome, `ffmpeg` on
`PATH`, and the Windows fonts already installed (`Microsoft YaHei`, `Segoe UI`).

## Scenes

| Time | Chinese | English |
| --- | --- | --- |
| 0.0–3.2 | Logo, `按住再说` / `HOLD ON` | Logo, `Hold On` / `按住再说` |
| 3.2–9.6 | Typing; a stray `Enter` sends half a prompt; then `想换行` but `Enter` sends it | Typing; a stray `Enter` sends a half-written prompt; then `Wanted newline` but `Enter` sends it |
| 9.6–14.4 | Holding `Enter`: bar fills, sends; released early — nothing happens | Same |
| 14.4–18.6 | Holding the send button: ring fills; a tap does nothing | Same |
| 18.6–23.6 | The `设置 → 按住再说` page: switches, styles, duration | The `Settings → Hold On` page: switches, styles, duration |
| 23.6–28.6 | Repo, licence and where to find the page | Repo, licence and where to find the page |
