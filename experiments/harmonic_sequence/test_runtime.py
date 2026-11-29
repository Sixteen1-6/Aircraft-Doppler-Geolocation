"""Runtime regression tests for spawn initialization and bounded cache expansion.

All scratch data stays under the repository's ignored work directory. These
tests never read the real flight archive, spectrogram, or location answer keys.
"""
import contextlib
import io
import multiprocessing
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
US = ROOT / 'walkthrough/oyster_bay/us'
TEST_WORK = (ROOT / 'work/harmonic_sequence/runtime_tests').resolve()
TEST_WORK.mkdir(parents=True, exist_ok=True)
assert TEST_WORK.is_relative_to((ROOT / 'work').resolve())

# These are test-process environment settings. Spawned children inherit them,
# so common.py's import-time work directory stays isolated from actual runs.
os.environ['WALK_DATA'] = str(TEST_WORK)
os.environ['FLYLOC_DATA'] = str(TEST_WORK)
os.environ['RECORDING'] = str(US / 'recordings/TS01_v3')
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(US))

from stream_cache import ARRAY_NAMES, ensure_array_cache  # noqa: E402


def _child_marker():
    """Top-level function so the actual spawn worker can import/unpickle it."""
    import step4_score

    return os.getpid(), step4_score.G.get('runtime_test_marker'), step4_score.WORK


def _mapped_marker(_item):
    return _child_marker()


class SpawnInitialization(unittest.TestCase):
    def test_spawn_worker_receives_initializer_state(self):
        import step4_score

        key = 'runtime_test_marker'
        sentinel = object()
        previous = step4_score.G.get(key, sentinel)
        step4_score.G[key] = 'parent-only'
        try:
            # Always request spawn, even if the test is later run on Linux.
            # This catches the original Windows failure hidden by fork globals.
            with multiprocessing.get_context('spawn').Pool(
                1, initializer=step4_score._init_worker, initargs=({key: 'initialized-child'},)
            ) as pool:
                pid, marker, child_work = pool.apply_async(_child_marker).get(timeout=60)
            self.assertNotEqual(pid, os.getpid())
            self.assertEqual(marker, 'initialized-child')
            self.assertEqual(step4_score.G[key], 'parent-only')
            self.assertTrue(Path(child_work).resolve().is_relative_to(TEST_WORK))
        finally:
            if previous is sentinel:
                step4_score.G.pop(key, None)
            else:
                step4_score.G[key] = previous


class WorkerBackend(unittest.TestCase):
    def test_thread_backend_maps_work_against_parent_globals(self):
        import step4_score

        # Identity checks exercise actual shared memory rather than merely
        # accepting an equal value that might have been serialized to a child.
        marker = {'identity': object()}
        with mock.patch.dict(step4_score.G, {'runtime_test_marker': marker}), \
                mock.patch.dict(os.environ, {'SCORE_BACKEND': 'thread'}):
            with step4_score._pool(2) as pool:
                results = pool.map_async(_mapped_marker, [0, 1]).get(timeout=10)
            self.assertEqual(len(results), 2)
            for pid, observed, worker_path in results:
                self.assertEqual(pid, os.getpid())
                self.assertIs(observed, marker)
                self.assertTrue(Path(worker_path).resolve().is_relative_to(TEST_WORK))

    def test_invalid_backend_is_rejected(self):
        import step4_score

        with mock.patch.dict(os.environ, {'SCORE_BACKEND': 'invalid-backend'}):
            with self.assertRaisesRegex(ValueError, 'process or thread'):
                step4_score._pool(1)


class StreamingCache(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='array-cache-', dir=TEST_WORK)
        self.folder = Path(self.temporary.name).resolve()
        # Verify containment before TemporaryDirectory's recursive cleanup.
        self.assertTrue(self.folder.is_relative_to(TEST_WORK))
        self.addCleanup(self.temporary.cleanup)
        self.source = self.folder / 'tiny.npz'
        self.arrays = dict(
            box=np.array([24., -125., 50., -66.]),
            icao=np.array(['a00001', 'a00002']),
            reg=np.array(['TEST1', 'TEST2']),
            type=np.array(['C172', 'DA40']),
            desc=np.array(['Test propeller', 'Unicode é']),
            cat=np.array(['A1', 'A1']),
            start=np.array([0, 2], dtype=np.int64),
            length=np.array([2, 2], dtype=np.int64),
            pts=np.arange(36, dtype=np.float64).reshape(4, 9),
        )
        self.arrays['pts'][1, 4] = np.nan
        self.assertEqual(set(self.arrays), set(ARRAY_NAMES))
        np.savez_compressed(self.source, **self.arrays)

    def convert(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return ensure_array_cache(self.source)

    def test_conversion_preserves_all_nine_arrays_and_supports_mmap(self):
        destination = self.convert()
        self.assertTrue((destination / 'COMPLETE').is_file())
        for name, expected in self.arrays.items():
            with self.subTest(array=name):
                actual = np.load(destination / f'{name}.npy', mmap_mode='r', allow_pickle=False)
                try:
                    self.assertIsInstance(actual, np.memmap)
                    self.assertEqual(actual.dtype, expected.dtype)
                    np.testing.assert_array_equal(actual, expected)
                finally:
                    # Windows will refuse temporary-directory cleanup while a
                    # memory map holds its file open.
                    actual._mmap.close()

    def test_complete_cache_is_reused_without_rewriting(self):
        destination = self.convert()
        before = {path.name: path.stat().st_mtime_ns for path in destination.iterdir()}
        with mock.patch('stream_cache.shutil.copyfileobj', side_effect=AssertionError('unexpected rewrite')):
            self.assertEqual(self.convert(), destination)
        after = {path.name: path.stat().st_mtime_ns for path in destination.iterdir()}
        self.assertEqual(before, after)

    def test_truncated_completed_member_is_refused(self):
        destination = self.convert()
        member = destination / 'pts.npy'
        with member.open('r+b') as f:
            f.truncate(member.stat().st_size - 8)
        with self.assertRaisesRegex(RuntimeError, 'missing or truncated'):
            self.convert()

    def test_mutated_source_is_not_reused(self):
        self.convert()
        before = self.source.stat()
        # Deterministic metadata mutation avoids relying on filesystem clock
        # granularity or compressed output changing size.
        os.utime(self.source, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            self.convert()

    def test_missing_archive_member_never_publishes_completion(self):
        np.savez_compressed(self.source, **{k: v for k, v in self.arrays.items() if k != 'pts'})
        with self.assertRaisesRegex(ValueError, 'exactly one pts.npy'):
            self.convert()
        self.assertFalse((self.source.with_suffix('.arrays') / 'COMPLETE').exists())


if __name__ == '__main__':
    unittest.main()
