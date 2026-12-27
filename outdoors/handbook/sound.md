# Give the swimmer a sound

Watch the [river film](../river/river.mp4) once with the volume down. Pick the instant when the fish seems to put on speed. Now listen to the [instrumental track](../river/audio/music.m4a) with the picture hidden. Mark the point where the phrase gathers pace. Compare those marks before touching a volume control.

The music becomes busier between eight and ten seconds. That gives the eye a cue to follow the fish. If a new cut moves the dash to another part of the shot, try moving the phrase with it. Turning the score up will leave the timing where it was.

## Listen for three different things

First play the [water track](../river/audio/water.m4a). Listen for a bed of sound that continues through the shot, then for short events that stand out from it. The rush has a wider shape in time than the little drops. Imagine a camera traveling with the fish. A rush that starts with the movement and relaxes as the fish settles can give that camera a sense of speed.

Then play the [mix](../river/audio/mix.m4a). Start quietly. Can you still follow the water when the notes get closer together? Compare headphones and a small speaker if both are available. Write down the time and the sound that disappears. “At nine seconds the rush covers the little notes” gives an editor a specific change to try.

Finally listen across the join. Put two copies of the same WAV next to each other in an editor. Place the playhead a few seconds before the join and close your eyes. A tick points to the waveform. A sudden change of mood points to the arrangement. If the copies play smoothly together but a browser pauses between repeats, check the player.

## How the tracks were made

Gemini Carbon in Antigravity wrote the original instrumental passage as [Python synthesis code](../river/audio/score.py). The session timed out during the final array calculation. The recovered passage contained the musical events. Completing the calculation and setting levels made it possible to render them locally on a CPU. The separate request for underwater effects timed out without returning audio code.

The [effects script](../river/audio/effects.py) adapts water sounds Gemini had already designed for the [garden film](../sound/garden.mp4). Lower frequency bands give the flow more weight. The swell follows the dash. These sounds illustrate the shot. A hydrophone recording would be a different source of evidence for what a river actually sounds like.

Compare the [trail film](../sound/trail.mp4). The trail and garden each draw on 24 seconds of separate music and effects. The 14 second trail cut and nine second garden cut fade out. The 16 second river study brings sound from the end around to the beginning so the current can continue.

## Make a second mix without changing the picture

A stem is a separate track that starts at the same instant as its companions. Keep the music and water stems together, even if you expect to deliver just one movie. That way an editor can adjust the rush for a quiet room without asking for another render of the fish.

Use a copy of the collection. The following shell commands start in the `outdoors` directory. The reference run used Python 3.14.4, NumPy 2.4.6 and FFmpeg 7.0.2 with ffprobe. The first command creates a new working directory. Keep the same terminal open for the next commands.

```sh
out="$(mktemp -d)"
python3 -B river/audio/render.py "$out"
python3 -B river/audio/compare.py "$out"
```

The [settings](../river/audio/settings.json) record the noise seed and the original gains. For a second cut, try a little more water relative to the music. Here the two gains are linear multipliers. The command selects only the existing picture from the film and combines it with the new sound. The output has a new name and FFmpeg refuses to replace an existing file.

```sh
ffmpeg -nostdin -v error -n -i river/river.mp4 \
  -i "$out/music.wav" -i "$out/water.wav" \
  -filter_complex "[1:a][2:a]amix=inputs=2:weights='0.70 0.45':normalize=0[a]" \
  -map 0:v:0 -map "[a]" -c:v copy -c:a aac -b:a 192k \
  -movflags +faststart "$out/second-mix.mp4"
```

## Check what changed

```sh
ffprobe -v error -show_entries stream=codec_name,sample_rate,channels,duration,nb_frames \
  -of compact "$out/second-mix.mp4"
for file in river/river.mp4 "$out/second-mix.mp4"
do
  ffmpeg -v error -i "$file" -map 0:v:0 -c:v copy -f hash -
done
```

In the local test on 27 December 2026 UTC, ffprobe reported 16 seconds for both streams, 384 video frames and stereo audio at 48 kHz. The two video hashes matched. That comparison applies to the encoded picture stream. Audio and container bytes can change independently.

The [original mix checks](../river/audio/checks.json) measured 768,000 sample frames per stereo track. The decoded AAC mix peaked at about −1.63 dBFS. The second mix peaked at about −4.96 dBFS. Neither reached full scale. Match the perceived volume before choosing between cuts. Then return to the moment you marked at the start and decide which version makes the change of pace easier to follow.
