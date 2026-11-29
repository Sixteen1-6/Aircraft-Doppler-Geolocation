"""Convert an existing flyloc NPZ cache to memory-mappable NPY arrays.

Each ZIP member is streamed in bounded chunks; no full points array is loaded
or concatenated. The data bytes are unchanged. Readers must require COMPLETE
before opening the array directory. This utility does not fetch flight data.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import zipfile


ARRAY_NAMES = ('box', 'icao', 'reg', 'type', 'desc', 'cat', 'start', 'length', 'pts')
CHUNK_BYTES = 1024 * 1024


def ensure_array_cache(npz_path):
    """Return cache.with_suffix('.arrays'), copying a completed NPZ if needed.

    Only the fixed expected member names are copied. ZIP paths are never used
    as destination paths, and member CRC checks are performed by ZipFile while
    streaming to EOF. Each NPY and the completion marker are replaced atomically.
    """
    source = Path(npz_path).resolve()
    stat = source.stat()
    destination = source.with_suffix('.arrays')
    marker = destination / 'COMPLETE'
    source_info = {'path': str(source), 'size_bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns}
    if marker.exists():
        completed = json.loads(marker.read_text(encoding='utf-8'))
        if completed.get('source') != source_info:
            raise RuntimeError(f'Array cache source changed; refusing to reuse {destination}')
        for name in ARRAY_NAMES:
            path = destination / f'{name}.npy'
            if not path.is_file() or path.stat().st_size != completed['members'][name]['size_bytes']:
                raise RuntimeError(f'Completed array cache is missing or truncated: {path}')
        return destination

    destination.mkdir(parents=True, exist_ok=True)
    members = {}
    with zipfile.ZipFile(source, 'r') as archive:
        names = archive.namelist()
        for name in ARRAY_NAMES:
            member_name = f'{name}.npy'
            if names.count(member_name) != 1:
                raise ValueError(f'Expected exactly one {member_name} in {source}')
        for name in ARRAY_NAMES:
            info = archive.getinfo(f'{name}.npy')
            output = destination / f'{name}.npy'
            temporary = destination / f'{name}.npy.{os.getpid()}.tmp'
            print(f'Streaming {name}: {info.file_size / 1e6:.1f} MB', flush=True)
            with archive.open(info, 'r') as reader, temporary.open('wb') as writer:
                shutil.copyfileobj(reader, writer, length=CHUNK_BYTES)
                writer.flush()
                os.fsync(writer.fileno())
            if temporary.stat().st_size != info.file_size:
                raise IOError(f'Truncated streamed array: {temporary}')
            temporary.replace(output)
            members[name] = {'size_bytes': info.file_size, 'zip_crc32': info.CRC}

    # Fail if another process replaced the source while extraction was running.
    after = source.stat()
    if (after.st_size, after.st_mtime_ns) != (stat.st_size, stat.st_mtime_ns):
        raise RuntimeError('Source NPZ changed during conversion; no completion marker written')
    manifest = {'format': 'flyloc-npy-directory-v1', 'source': source_info, 'members': members}
    manifest_path = destination / 'manifest.json'
    manifest_tmp = destination / f'manifest.json.{os.getpid()}.tmp'
    manifest_tmp.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    manifest_tmp.replace(manifest_path)
    marker_tmp = destination / f'COMPLETE.{os.getpid()}.tmp'
    marker_tmp.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    marker_tmp.replace(marker)
    print(f'Array cache complete: {destination}', flush=True)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('npz_path', type=Path)
    args = parser.parse_args()
    print(ensure_array_cache(args.npz_path), flush=True)


if __name__ == '__main__':
    main()
