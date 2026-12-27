"""Capture the swimming viewer offline as a JPEG still or silent H.264 movie."""
from argparse import ArgumentParser, ArgumentTypeError
from base64 import b64decode
from contextlib import contextmanager
from fractions import Fraction
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlencode
import json
import os
import shutil
import subprocess

from .screen import SITE, serve
from .settings import configure, file_hash


def seconds(value):
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ArgumentTypeError('Choose a finite time in seconds') from exc


def options(movie, argv=None):
    p = ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path, help='New .jpg or .mp4 file')
    p.add_argument('--kind', choices=('film', 'anatomy'), default='film')
    for name in ('width', 'height', 'fps'):
        p.add_argument('--' + name, type=int, default=movie[name])
    p.add_argument('--detail', choices=('compact', 'studio', 'cinema'), default=movie['detail'])
    p.add_argument('--backend', choices=('vulkan', 'software'), default=movie.get('backend', 'software'))
    p.add_argument('--at', type=seconds, help='Still time or first movie frame, in seconds')
    args = p.parse_args(argv)
    if args.output.exists() or args.output.is_symlink():
        p.error('Choose an unused output name')
    suffix = args.output.suffix.lower()
    if suffix not in ('.jpg', '.jpeg', '.mp4'):
        p.error('Use .jpg or .mp4')
    args.still = suffix != '.mp4'
    if min(args.width, args.height, args.fps) <= 0:
        p.error('Size and frame rate must be positive')
    if not args.still and (args.width % movie['part'] or args.height % movie['part']):
        p.error('Use even movie dimensions for chroma subsampling')
    duration = Fraction(str(movie['seconds' if args.kind == 'film' else 'anatomy']))
    if args.at is None:
        args.at = Fraction(str(movie['still'])) if args.still else Fraction(0)
    if not 0 <= args.at < duration:
        p.error(f'Choose a time from zero up to but excluding {duration} seconds')
    args.count = 1 if args.still else ceil((duration - args.at) * args.fps)
    return args


@contextmanager
def viewer(args, movie, report):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as runtime:
        executable = os.environ.get('FIELDWORK_CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
        browser = runtime.chromium.launch(headless=True, executable_path=executable,
                                         args=movie['browser'] + movie[args.backend])
        try:
            page = browser.new_page(viewport=dict(width=args.width, height=args.height),
                                    device_scale_factor=1, service_workers='block')
            page.set_default_timeout(movie['timeout'])
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda event: errors.append(event.text) if event.type == 'error' else None)
            page.route('**/*', serve)
            page.goto(SITE + 'current.html?' + urlencode(dict(capture=1, quality=args.detail)))
            page.wait_for_function("typeof window.channel?.frame === 'function'")
            report['renderer'] = page.evaluate("""() => {
                const gl = Array.from(document.querySelectorAll('canvas'))
                    .map(c => c.getContext('webgl2')).find(Boolean);
                if (!gl) return window.channel.rendererName || 'WebGL context unavailable';
                const ext = gl.getExtension('WEBGL_debug_renderer_info');
                return gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
            }""")
            print('Renderer', report['renderer'], flush=True)

            def capture(t):
                uri = page.evaluate('([t, kind]) => window.channel.frame(t, kind)', [float(t), args.kind])
                if errors:
                    raise RuntimeError('Browser errors\n' + '\n'.join(errors))
                if not isinstance(uri, str) or not uri.startswith('data:image/jpeg;base64,'):
                    raise ValueError(f'Expected a JPEG data URL at {t} seconds')
                raw = b64decode(uri.partition(',')[-1], validate=True)
                if not raw.startswith(b'\xff\xd8') or not raw.endswith(b'\xff\xd9'):
                    raise ValueError(f'Incomplete JPEG at {t} seconds')
                return raw

            yield capture
            if errors:
                raise RuntimeError('Browser errors\n' + '\n'.join(errors))
        finally:
            browser.close()


@contextmanager
def writer(dest, args, movie, codec):
    if args.still:
        with dest.open('xb') as stream:
            yield stream.write
        return
    threads = str(movie['threads'])
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin',
               '-filter_threads', threads, '-threads', threads, '-f', 'image2pipe',
               '-c:v', 'mjpeg', '-framerate', str(args.fps), '-i', 'pipe:0', '-an',
               '-c:v', codec['codec'], '-threads', threads, '-preset', codec['preset'],
               '-crf', str(movie['quality']), '-pix_fmt', codec['pixelFormat'],
               '-movflags', '+faststart', str(dest)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        try:
            yield proc.stdin.write
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError(f'FFmpeg exited with status {proc.returncode}')


def verify(path, args):
    fields = 'codec_type,codec_name,width,height,nb_frames,r_frame_rate,duration_ts,time_base'
    command = ['ffprobe', '-loglevel', 'error', '-show_entries', 'stream=' + fields,
               '-of', 'json', str(path)]
    streams = json.loads(subprocess.check_output(command))['streams']
    if len(streams) != 1 or streams[0]['codec_type'] != 'video':
        raise RuntimeError('Expected one silent video stream')
    s = streams[0]
    if (s['width'], s['height']) != (args.width, args.height):
        raise RuntimeError(f"Capture size was {s['width']} x {s['height']}, expected {args.width} x {args.height}")
    if args.still:
        if s['codec_name'] != 'mjpeg':
            raise RuntimeError('Expected a JPEG still')
    else:
        duration = int(s['duration_ts']) * Fraction(s['time_base'])
        if (s['codec_name'] != 'h264' or int(s['nb_frames']) != args.count
                or Fraction(s['r_frame_rate']) != args.fps or duration != Fraction(args.count, args.fps)):
            raise RuntimeError(f'Unexpected movie metadata {s}')
        s['seconds'] = float(duration)
    return s


def sample_memory(report):
    """Sum resident bytes across this process tree, including shared mappings."""
    try:
        import psutil
    except ImportError:
        report['memory'] = 'Install psutil for process tree sampling'
        return
    parent = psutil.Process()
    total = 0
    for process in [parent, *parent.children(recursive=True)]:
        try:
            total += process.memory_info().rss
        except psutil.Error:
            continue
    key = 'sampledPeakSummedRssBytes'
    report[key] = max(report.get(key, 0), total)


def main(argv=None):
    config = configure('current', 'exports')[1]
    movie, codec = config['current']['movie'], config['exports']['movie']
    args = options(movie, argv)
    path = args.output.absolute()
    path.parent.mkdir(exist_ok=True, parents=True)
    start = monotonic()
    report = dict(output=path.name, kind=args.kind, detail=args.detail, backend=args.backend,
                  startSeconds=float(args.at), frames=args.count)
    with TemporaryDirectory(dir=path.parent) as root:
        dest = Path(root) / ('frame.jpg' if args.still else 'clip.mp4')
        with viewer(args, movie, report) as capture, writer(dest, args, movie, codec) as write:
            for index in range(args.count):
                write(capture(args.at + Fraction(index, args.fps)))
                if index % args.fps == 0 or index + 1 == args.count:
                    sample_memory(report)
                    elapsed = round(monotonic() - start, movie['precision'])
                    print(f'{index + 1}/{args.count} frames in {elapsed} s', flush=True)
        report.update(stream=verify(dest, args), sha256=file_hash(dest), bytes=dest.stat().st_size)
        os.link(dest, path)
    report['elapsedSeconds'] = round(monotonic() - start, movie['precision'])
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    return report


if __name__ == '__main__':
    main()
