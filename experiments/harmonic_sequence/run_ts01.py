"""Prepare real TS01 data and regenerate all three v3 searches on Windows.

Uses committed measured events and v3 scoring settings. No answer key is used.
All large artifacts/logs are under ignored work/shared_ts01.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[2]
US = ROOT / 'walkthrough/oyster_bay/us'
DATA = ROOT / 'work/shared_ts01'
REC = US / 'recordings/TS01_v3'
SPEC = DATA / 'TS01_v3_4khz.spec.npz'


def environment():
    return dict(os.environ, WALK_DATA=str(DATA), FLYLOC_DATA=str(DATA),
                RECORDING=str(REC), SPEC=str(SPEC), SCORE_WORKERS='4', SCORE_BACKEND='thread',
                OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                ANSWER_KEY=str(DATA / 'no_answer_key.json'))


def prepare():
    os.environ.update(environment())
    sys.path.insert(0, str(ROOT / 'flyover-locate'))
    from flyloc import adsb
    DATA.mkdir(parents=True, exist_ok=True)
    cache = adsb.extract('2024-04-06', (24., -125., 50., -66.), workers=2)
    print(cache, flush=True)
    from stream_cache import ensure_array_cache
    print(ensure_array_cache(cache), flush=True)
    adsb.type_table()
    if SPEC.exists():
        try:
            with zipfile.ZipFile(SPEC) as saved:
                if saved.testzip() is not None:
                    raise zipfile.BadZipFile('Incomplete spectrum')
        except zipfile.BadZipFile:
            SPEC.replace(SPEC.with_suffix('.incomplete'))
    if not SPEC.exists():
        sys.path.insert(0, str(ROOT / 'audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts'))
        sys.path.append(str(ROOT / 'work/harmonic_sequence/deps'))
        import imageio_ffmpeg
        from afg.audio import compute_spectrogram, save_spec, load_audio
        binary = DATA / 'bin/ffmpeg.exe'
        binary.parent.mkdir(parents=True, exist_ok=True)
        if not binary.exists():
            shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), binary)
        os.environ['PATH'] = str(binary.parent) + os.pathsep + os.environ.get('PATH', '')
        clip = ROOT / 'test-suite/clips/TS01.flac'
        audio, fs, _ = load_audio(clip, fs=4000)
        temporary = SPEC.with_suffix('.tmp.npz')
        save_spec(compute_spectrogram(audio, fs), temporary, source=clip)
        temporary.replace(SPEC)
        print(f'Prepared {SPEC}', flush=True)


def searches():
    env = environment()
    cfg = json.loads((REC / 'config.json').read_text())
    for search in cfg['searches']:
        name = search['dir']
        env['RECORDING'] = str(REC / name)
        dest = DATA / 'us/TS01_v3' / name
        dest.mkdir(parents=True, exist_ok=True)
        for step, product in [('step2_pairs', 'pairs.npz'), ('step3_quiet', 'pairs_quiet.npz'),
                              ('step4_score', 'ranked.json')]:
            if (dest / product).exists():
                print(f'Skip complete {name or "primary"} {step}', flush=True)
                continue
            log = dest / f'{step}.log'
            print(f'Running {name or "primary"} {step}; log {log}', flush=True)
            with log.open('w', encoding='utf-8') as out:
                p = subprocess.run([sys.executable, '-u', str(US / f'{step}.py')],
                                   cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT)
            if p.returncode:
                print('\n'.join(log.read_text(encoding='utf-8').splitlines()[-12:]), flush=True)
                raise SystemExit(p.returncode)
    env['RECORDING'] = str(REC)
    log = DATA / 'baseline_holdout.log'
    print(f'Running v3 baseline confirmation; log {log}', flush=True)
    with log.open('w', encoding='utf-8') as out:
        subprocess.run([sys.executable, '-u', str(US / 'step5_holdout.py')],
                       cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, check=True)
    print('Baseline finished', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('prepare', 'search'))
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare()
    else:
        searches()


if __name__ == '__main__':
    main()
