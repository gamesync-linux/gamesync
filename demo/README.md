# Demo video

Makes `docs/demo.gif` (and an MP4) from a fake world: invented games with generated art,
a week of backups, and an rclone alias as "the cloud". Your real Steam, config and cloud
are never touched, and Steam is never opened or closed.

```bash
python3 -I demo/build.py /tmp/gamesync-demo        # build the fake world (wipes that folder)
python3 demo/serve.py /tmp/gamesync-demo &         # dashboard on port 47900
python3 demo/record.py /tmp/gamesync-demo /tmp/out # headless Brave/Chromium + ffmpeg
python3 demo/record.py /tmp/gamesync-demo /tmp/out --shot   # one screenshot per step instead
```

The steps are in `scenario.py`. Rebuild the world before each recording (the demo changes it).
Needs Python with Pillow, ffmpeg, and a Chromium-based browser.
