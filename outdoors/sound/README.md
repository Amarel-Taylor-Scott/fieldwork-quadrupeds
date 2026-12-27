# Sound for two outdoor studies

[Trail film](trail.mp4) · [Trail music](trail_music.m4a) · [Trail effects](trail_fx.m4a)<br>
[Garden film](garden.mp4) · [Garden music](garden_music.m4a) · [Garden effects](garden_fx.m4a)

Gemini Carbon in Google Antigravity CLI 1.6.4 composed original instrumental cues and wrote the synthesis code. The session offered no native music renderer. The first response timed out during the final effect. The same model completed the garden effects in a second response. The two sections are joined in [score.py](score.py). A guard keeps the wind envelope nonnegative before a fractional power. Another checks for finite samples before encoding. Audio uses oscillators, envelopes and filtered noise, without field recordings.

Each music and effects file runs for 24 seconds. The trail film uses the first 14 seconds of its pair, and the garden film uses the first 9 seconds of its pair. [Mix settings](mix.json) give the gains and fade times. [Checks](checks.json) record decoded peaks and confirm identical encoded video streams to the silent versions.

## Rebuild

Use Python 3, NumPy, FFmpeg and ffprobe. From this folder, render into a new directory. The mix command refuses to overwrite existing files.

```sh
src="$PWD"
work="$(mktemp -d)"
cd "$work"
python3 -Werror "$src/score.py"
python3 "$src/mix.py" "$work/playback"
```

Each WAV contains 48 kHz, 16-bit stereo. The mixed MP4 files share the silent films’ original video stream. AAC encoding can differ with FFmpeg versions.
