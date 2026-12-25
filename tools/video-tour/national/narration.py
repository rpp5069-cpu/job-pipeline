"""Generates narration clips with the tour's voice.

    python narration.py                 # every line whose audio is "kokoro" in script.json
    python narration.py filters-03 ...   # just these lines
    python narration.py --all           # every line (the voice is deterministic, so baseline lines come out the same)

Settings come from config.json: Kokoro v1.0 (kokoro-onnx 0.6.1), voice af_heart, speed 0.9, en-us.
Kokoro writes 24 kHz audio; it is resampled to 48 kHz with soxr (never relabelled: relabelling speeds the voice up)
and scaled by the mix gain (0.92). Spoken text = the caption with config.json's substitutions applied, unless a line
sets "spoken" itself. Output: work/narration/<line id>.wav (git-ignored).
"""
import json, os, subprocess, sys
from common import KIT, WORK, load_config, load_script, spoken_text

def main(argv):
    cfg = load_config(); script = load_script(cfg)
    v = cfg['voice']; mix = cfg['mix']
    from kokoro_onnx import Kokoro
    models = os.path.join(WORK, 'models')
    k = Kokoro(os.path.join(models, v['model']), os.path.join(models, v['voices']))
    if '--all' in argv: todo = script['lines']
    elif argv: todo = [l for l in script['lines'] if l['id'] in argv]
    else: todo = [l for l in script['lines'] if l['audio'] == 'kokoro']
    out = os.path.join(WORK, 'narration'); os.makedirs(out, exist_ok=True)
    import soundfile as sf
    for ln in todo:
        text = spoken_text(ln, cfg)
        audio, sr = k.create(text, voice=v['voice'], speed=v['speed'], lang=v['lang'])
        assert sr == v['native_rate'], sr
        raw = os.path.join(out, ln['id'] + '.24k.wav'); sf.write(raw, audio, sr)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f"aresample={mix['sample_rate']}:resampler={mix['resampler']},volume={mix['gain']}",
                        '-ac', str(mix['channels']), '-c:a', 'pcm_s16le', os.path.join(out, ln['id'] + '.wav')], check=True)
        os.remove(raw)
        print('made', ln['id'], '|', text)

if __name__ == '__main__':
    main(sys.argv[1:])
