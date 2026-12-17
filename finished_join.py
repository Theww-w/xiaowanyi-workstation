"""Explicit local merge with smooth crossfade transitions, without modifying originals."""
from pathlib import Path
import tempfile


def _has_audio(path):
    import subprocess
    import studio as s
    ffprobe = Path(s.HOME) / 'runtime/ffprobe'
    if not ffprobe.is_file():
        return False
    res = subprocess.run(
        [str(ffprobe), '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', str(path)],
        capture_output=True, text=True
    )
    return bool(res.stdout.strip())


def join_with_transition(clips, out_mp4, fade=0.30, silent=False, size=None):
    """Concatenate >=2 clips with smooth xfade video + acrossfade audio transitions."""
    import studio as s
    clips = [Path(p).resolve() for p in clips]
    out_mp4 = Path(out_mp4).resolve()
    if len(clips) == 1:
        import shutil
        shutil.copy2(clips[0], out_mp4)
        return s.probe(out_mp4)[0]

    durations = [float(s.probe(p)[0]) for p in clips]
    if size is None:
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix='xwy-size-') as td:
            sample = Path(td) / 'f.jpg'
            s.frame(clips[0], 0.1, sample)
            with Image.open(sample) as im:
                size = im.size
    w, h = size
    # Ensure even dimensions for libx264
    w = w - (w % 2)
    h = h - (h % 2)

    all_audio = (not silent) and all(_has_audio(p) for p in clips)
    args = ['-y']
    for p in clips:
        args += ['-i', str(p)]

    v_filters = []
    for i in range(len(clips)):
        v_filters.append(f'[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p[v{i}]')

    cur_v = '[v0]'
    offset = durations[0] - fade
    for i in range(1, len(clips)):
        nxt = f'[v{i}]'
        out_v = '[vout]' if i == len(clips) - 1 else f'[vt{i}]'
        off = max(0.1, offset)
        v_filters.append(f'{cur_v}{nxt}xfade=transition=fade:duration={fade:.2f}:offset={off:.3f}{out_v}')
        cur_v = out_v
        offset = off + durations[i] - fade

    if all_audio:
        cur_a = '[0:a]'
        for i in range(1, len(clips)):
            nxt_a = f'[{i}:a]'
            out_a = '[aout]' if i == len(clips) - 1 else f'[at{i}]'
            v_filters.append(f'{cur_a}{nxt_a}acrossfade=d={fade:.2f}{out_a}')
            cur_a = out_a

    fc = ';'.join(v_filters)
    args += ['-filter_complex', fc, '-map', '[vout]']
    if all_audio:
        args += ['-map', '[aout]', '-c:a', 'aac', '-b:a', '128k']
    else:
        args += ['-an']
    args += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-movflags', '+faststart', str(out_mp4)]
    s.ff(*args)
    return s.probe(out_mp4)[0]


def merge(clips, output):
    import studio as s
    from PIL import Image
    clips = [Path(p).resolve() for p in clips]
    output = Path(output).resolve()
    if len(clips) < 2 or output in clips:
        raise ValueError('至少两条视频，输出不能覆盖原片。')
    for p in clips:
        s.probe(p)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='xiaowanyi-join-', dir=output.parent) as t:
        folder = Path(t)
        sample = folder / 'frame.jpg'
        s.frame(clips[0], .1, sample)
        with Image.open(sample) as im:
            size = im.size
        tmp_out = folder / '成片.mp4'
        try:
            duration = join_with_transition(clips, tmp_out, fade=0.30, silent=False, size=size)
        except Exception:
            duration = s.join(clips, tmp_out, size)
        # Burn auto-recognized subtitles + bottom-right AI disclaimer via ASS (immune to drawtext .ttc garbled glyphs)
        ass_file = folder / 'subtitles.ass'
        total_dur = s.probe(tmp_out)[0]
        def _ass_ts(sec):
            h = int(sec // 3600); m = int((sec % 3600) // 60); sc = int(sec % 60); cs = int(round((sec - int(sec)) * 100))
            return f'{h}:{m:02d}:{sc:02d}.{cs:02d}'
        ass_lines = [
            '[Script Info]',
            'ScriptType: v4.00+',
            f'PlayResX: {size[0]}',
            f'PlayResY: {size[1]}',
            '',
            '[V4+ Styles]',
            'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
            'Style: Speech,PingFang SC,34,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,0,2,20,20,64,1',
            'Style: Disclaimer,PingFang SC,22,&H20FFFFFF,&H000000FF,&H50000000,&H00000000,0,0,0,0,100,100,0,0,1,1.5,0,3,20,22,20,1',
            '',
            '[Events]',
            'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
            f'Dialogue: 1,0:00:00.00,{_ass_ts(total_dur)},Disclaimer,,0,0,0,,本视频为AI合成，仅供参考',
        ]
        try:
            from audio_review import recognize
            rows, _ = recognize(tmp_out, folder / 'asr')
            for r in rows:
                txt = str(r.get('text') or '').strip()
                if txt:
                    ass_lines.append(f'Dialogue: 0,{_ass_ts(float(r["start"]))},{_ass_ts(float(r["end"]))},Speech,,0,0,0,,{txt}')
        except Exception:
            pass
        ass_file.write_text('\n'.join(ass_lines), encoding='utf-8')
        esc_ass = str(ass_file).replace('\\', '/').replace(':', '\\:').replace("'", "\\'")
        final_out = folder / '成片_带字幕水印.mp4'
        s.ff('-y', '-i', str(tmp_out), '-vf', f"ass='{esc_ass}'", '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-c:a', 'copy', '-movflags', '+faststart', str(final_out))
        duration = s.probe(final_out)[0]
        final_out.replace(output)
    s.save(output.with_suffix('.来源.json'), {'输入顺序': [str(p) for p in clips], '时长': duration, '原片保留': True, '转场': 'fade_0.30s', '右下角标识': '本视频为AI合成，仅供参考'})
    return output
