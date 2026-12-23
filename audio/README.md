# Recordings

| File | Source | Recorded | Length | Where |
| --- | --- | --- | --- | --- |
| `oyster_bay.webm` | [youtu.be/4CxVxuMVkMc](https://youtu.be/4CxVxuMVkMc), "Unknown location - raw audio" by colsto, YouTube format 251 (Opus) | 2026-09-08 | 60 min | Oyster Bay, NY (the video gives the answer) |
| `PersonalAudioCabin.wav` | Own recording, iPhone 16 Pro video (`IMG_4397.MOV`), stereo audio track converted to 48 kHz 16-bit PCM | 2026-11-28, start 22:07:47 UTC | 73 min 43 s | Not recorded here | <!-- private -->

`oyster_bay.webm` is the challenge clip from colsto's video
["I discovered a sound that leaks your exact location"](https://www.youtube.com/watch?v=UytYrhYLOKI). It belongs to its
author, so the public copy of this repository doesn't hold it. This downloads it from YouTube into `~/flyover-data/audio/`
and checks that it is the same file:

```bash
python scripts/fetch_data.py clip oyster_bay
```

SHA-256: `6884324b4fb9babbc89b10de71f283dd338766a15d2fbd1aeedb52216276692d`

`PersonalAudioCabin.wav` is a personal recording: keep it private. SHA-256: `a1f664740109b3f81992bdcd9cd6f7c7dfb6510af09015dc0d88a99c1629c52e`. <!-- private -->
