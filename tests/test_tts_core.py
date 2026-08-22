"""Tests for the shared TTS core (api/core/tts.py).

These lock in the behaviour that the 533-minute audiobook back catalogue was
produced with. The chunker in particular must not drift: a change to chunk
boundaries changes where silence is inserted, which changes the audio.
"""

import inspect
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from api.core import tts as tts_core  # noqa: E402
from api.core.tts import ModelCapabilities, split_into_chunks  # noqa: E402


class TestChunker(unittest.TestCase):
    def test_packs_sentences_up_to_max_chars(self):
        # Packing is the whole prosody benefit — sentences sharing a chunk
        # share a pitch contour.
        text = "One two three. Four five six. Seven eight nine."
        self.assertEqual(len(split_into_chunks(text, max_chars=230)), 1)

    def test_splits_when_pack_would_exceed_max_chars(self):
        text = " ".join(f"Sentence number {i} here." for i in range(40))
        chunks = split_into_chunks(text, max_chars=100)
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertLessEqual(len(c), 100)

    def test_never_spans_a_blank_line(self):
        # Blank lines are hard boundaries regardless of max_chars. This is why
        # raising chunk size does nothing for text that is blank-line separated.
        text = "First sentence.\n\nSecond sentence.\n\nThird sentence."
        self.assertEqual(len(split_into_chunks(text, max_chars=2000)), 3)

    def test_single_newlines_are_joined(self):
        text = "First sentence.\nSecond sentence.\nThird sentence."
        self.assertEqual(len(split_into_chunks(text, max_chars=2000)), 1)

    def test_overlong_sentence_falls_back_to_comma_split(self):
        text = "alpha, " * 60 + "omega."
        chunks = split_into_chunks(text, max_chars=100)
        self.assertGreater(len(chunks), 1)

    def test_empty_and_whitespace_yield_no_chunks(self):
        self.assertEqual(split_into_chunks(""), [])
        self.assertEqual(split_into_chunks("   \n\n  \n "), [])

    def test_default_max_chars_is_the_back_catalogue_value(self):
        # 230 is what the existing renders used; changing it silently would
        # make every past render irreproducible.
        self.assertEqual(tts_core.DEFAULT_CHUNK_MAX_CHARS, 230)


class TestVoiceResolution(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = Path(tempfile.mkdtemp())

    def test_returns_none_when_absent(self):
        self.assertIsNone(tts_core.resolve_voice_path("nope", self.tmp))

    def test_finds_flat_file(self):
        (self.tmp / "alice.wav").write_bytes(b"")
        self.assertEqual(
            tts_core.resolve_voice_path("alice", self.tmp), self.tmp / "alice.wav"
        )

    def test_finds_subdirectory_reference(self):
        (self.tmp / "bob").mkdir()
        (self.tmp / "bob" / "reference.mp3").write_bytes(b"")
        self.assertEqual(
            tts_core.resolve_voice_path("bob", self.tmp),
            self.tmp / "bob" / "reference.mp3",
        )

    def test_extension_precedence_is_stable(self):
        # First extension in VOICE_EXTENSIONS wins when several exist.
        (self.tmp / "carol.mp3").write_bytes(b"")
        (self.tmp / "carol.wav").write_bytes(b"")
        self.assertEqual(
            tts_core.resolve_voice_path("carol", self.tmp), self.tmp / "carol.wav"
        )


class _StandardLike:
    """Mirrors ChatterboxTTS: no top_k, no norm_loudness."""

    sr = 24000

    def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
        ...

    def generate(self, text, repetition_penalty=1.2, min_p=0.05, top_p=1.0,
                 audio_prompt_path=None, exaggeration=0.5, cfg_weight=0.5,
                 temperature=0.8):
        ...


class _TurboLike:
    """Mirrors ChatterboxTurboTTS: has top_k and norm_loudness."""

    sr = 24000

    def prepare_conditionals(self, wav_fpath, exaggeration=0.5, norm_loudness=True):
        ...

    def generate(self, text, repetition_penalty=1.2, min_p=0.0, top_p=0.95,
                 audio_prompt_path=None, exaggeration=0.0, cfg_weight=0.0,
                 temperature=0.8, top_k=1000, norm_loudness=True):
        ...


class TestKwargGating(unittest.TestCase):
    """The core must adapt to the loaded checkpoint, not assume one.

    Passing Turbo's tuning to Standard raises TypeError; passing unsupported
    emotion/cfg values only spams a warning per chunk. Both are gated.
    """

    def _gen_kwargs(self, model, caps, exaggeration=0.5, cfg_weight=None):
        gen = {"audio_prompt_path": None, "temperature": 0.8, "repetition_penalty": 1.2}
        if caps.emotion:
            gen["exaggeration"] = exaggeration
        if caps.cfg and cfg_weight is not None:
            gen["cfg_weight"] = cfg_weight
        accepted = inspect.signature(model.generate).parameters
        return {k: v for k, v in gen.items() if k in accepted}

    def test_standard_accepts_emotion_and_cfg(self):
        caps = ModelCapabilities(emotion=True, cfg=True)
        kw = self._gen_kwargs(_StandardLike(), caps, cfg_weight=0.3)
        self.assertEqual(kw["exaggeration"], 0.5)
        self.assertEqual(kw["cfg_weight"], 0.3)

    def test_turbo_drops_both(self):
        caps = ModelCapabilities(emotion=False, cfg=False)
        kw = self._gen_kwargs(_TurboLike(), caps, cfg_weight=0.3)
        self.assertNotIn("exaggeration", kw)
        self.assertNotIn("cfg_weight", kw)

    def test_sampling_params_left_at_checkpoint_defaults(self):
        # Forcing one model's tuning onto the other degrades it, so the core
        # sets only the two values identical across both.
        caps = ModelCapabilities(emotion=False, cfg=False)
        for model in (_StandardLike(), _TurboLike()):
            kw = self._gen_kwargs(model, caps)
            for forced in ("min_p", "top_p", "top_k", "norm_loudness"):
                self.assertNotIn(forced, kw)

    def test_norm_loudness_only_passed_where_accepted(self):
        for model, expected in ((_StandardLike(), False), (_TurboLike(), True)):
            accepted = "norm_loudness" in inspect.signature(
                model.prepare_conditionals
            ).parameters
            self.assertEqual(accepted, expected)


class TestErrorTaxonomy(unittest.TestCase):
    """A memory wedge must not look like malformed input."""

    def test_recognises_allocator_failures(self):
        for msg in (
            "MPS backend out of memory (MPS allocated: 8.00 GB)",
            "RuntimeError: Invalid buffer size: 12.00 GB",
            "failed to allocate 2097152 bytes",
            "CUDA out of memory. Tried to allocate 200.00 MiB",
        ):
            self.assertTrue(
                tts_core.is_backend_exhaustion(RuntimeError(msg)), msg
            )
        self.assertTrue(tts_core.is_backend_exhaustion(MemoryError()))

    def test_does_not_misclassify_ordinary_errors(self):
        for msg in (
            "Audio prompt must be longer than 5 seconds!",
            "No text chunks parsed from input.",
            "shape mismatch in tensor",
        ):
            self.assertFalse(
                tts_core.is_backend_exhaustion(RuntimeError(msg)), msg
            )

    def test_http_mapping(self):
        from api.core.http_errors import as_http_exception

        cases = [
            (tts_core.VoiceNotFoundError("bob", ["alice"]), 404),
            (tts_core.ModelNotReadyError("loading"), 503),
            (tts_core.BackendExhaustedError("oom"), 503),
            (tts_core.InvalidInputError("empty"), 422),
            (RuntimeError("MPS backend out of memory"), 503),
            (ValueError("something else"), 500),
        ]
        for exc, expected in cases:
            self.assertEqual(as_http_exception(exc).status_code, expected, repr(exc))

    def test_voice_not_found_names_the_alternatives(self):
        exc = tts_core.VoiceNotFoundError("young_male_v4", ["young_male_v3", "sushil"])
        self.assertIn("young_male_v4", str(exc))
        self.assertIn("young_male_v3", str(exc))

    def test_retry_after_on_503_only(self):
        from api.core.http_errors import as_http_exception

        self.assertIn("Retry-After", as_http_exception(tts_core.BackendExhaustedError("x")).headers)
        # Non-retryable errors still carry the error marker, just no Retry-After.
        self.assertNotIn("Retry-After", as_http_exception(tts_core.InvalidInputError("x")).headers)

    def test_every_error_carries_a_machine_readable_code(self):
        from api.core.http_errors import ERROR_HEADER, as_http_exception

        expected = {
            tts_core.VoiceNotFoundError("v", []): "voice_not_found",
            tts_core.ModelNotReadyError("x"): "model_not_ready",
            tts_core.BackendExhaustedError("x"): "backend_exhausted",
            tts_core.InvalidInputError("x"): "invalid_input",
            ValueError("x"): "internal_error",
        }
        for exc, code in expected.items():
            self.assertEqual(as_http_exception(exc).headers.get(ERROR_HEADER), code, repr(exc))


class TestVoiceListing(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = Path(tempfile.mkdtemp())

    def test_empty_dir(self):
        self.assertEqual(tts_core.list_voices(self.tmp), [])

    def test_missing_dir(self):
        self.assertEqual(tts_core.list_voices(self.tmp / "nope"), [])

    def test_reports_duration_and_flags_short_prompts(self):
        import numpy as np
        import soundfile as sf

        sr = 22050
        sf.write(str(self.tmp / "longenough.wav"), np.zeros(sr * 8, dtype="float32"), sr)
        sf.write(str(self.tmp / "tooshort.wav"), np.zeros(sr * 2, dtype="float32"), sr)

        by_name = {v["name"]: v for v in tts_core.list_voices(self.tmp)}
        self.assertAlmostEqual(by_name["longenough"]["seconds"], 8.0, places=1)
        self.assertEqual(by_name["longenough"]["sample_rate"], sr)
        self.assertFalse(by_name["longenough"]["too_short"])
        # prepare_conditionals asserts > 5s, so this one would fail mid-render.
        self.assertTrue(by_name["tooshort"]["too_short"])

    def test_unreadable_file_reports_error_rather_than_vanishing(self):
        (self.tmp / "broken.wav").write_bytes(b"not audio")
        entry = tts_core.list_voices(self.tmp)[0]
        self.assertEqual(entry["name"], "broken")
        self.assertIsNone(entry["seconds"])
        self.assertIn("error", entry)


class TestVoiceListingIsApiSurface(unittest.TestCase):
    """These field names are a published contract, not an implementation detail.

    storypipe's render preflight parses /v1/voices and keys on `name` and
    `too_short`. Their check fails OPEN — a rename degrades it to no validation
    at all rather than raising — so renaming a field here would silently
    disable voice validation on their side and reintroduce the wrong-voice
    render this work removed.

    If you need to change a name, add the new one alongside the old and
    coordinate removal. This test failing is the intended alarm.
    """

    REQUIRED_FIELDS = {"name", "file", "seconds", "sample_rate", "channels", "too_short"}

    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        self.tmp = Path(tf.mkdtemp())
        sf.write(str(self.tmp / "ok.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)
        sf.write(str(self.tmp / "short.wav"), np.zeros(22050 * 2, dtype="float32"), 22050)

    def test_field_names_are_stable(self):
        for entry in tts_core.list_voices(self.tmp):
            missing = self.REQUIRED_FIELDS - set(entry)
            self.assertEqual(missing, set(), f"missing published fields: {missing}")

    def test_too_short_is_a_bool_not_a_truthy_value(self):
        # Their preflight branches on it directly.
        by_name = {v["name"]: v for v in tts_core.list_voices(self.tmp)}
        self.assertIs(by_name["ok"]["too_short"], False)
        self.assertIs(by_name["short"]["too_short"], True)

    def test_seconds_is_numeric_when_readable(self):
        by_name = {v["name"]: v for v in tts_core.list_voices(self.tmp)}
        self.assertIsInstance(by_name["ok"]["seconds"], float)

    def test_unreadable_entry_keeps_the_same_keys(self):
        # A broken voice must not change the shape callers parse — it reports
        # nulls plus an `error`, so a preflight can distinguish "absent" from
        # "present but unusable" without a KeyError.
        (self.tmp / "broken.wav").write_bytes(b"not audio")
        entry = next(v for v in tts_core.list_voices(self.tmp) if v["name"] == "broken")
        self.assertEqual(self.REQUIRED_FIELDS - set(entry), set())
        self.assertIn("error", entry)


class TestFingerprints(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = Path(tempfile.mkdtemp())

    def test_none_when_empty(self):
        self.assertEqual(tts_core.voices_fingerprint(self.tmp), "none")

    def test_changes_when_a_voice_changes(self):
        import numpy as np
        import soundfile as sf

        sf.write(str(self.tmp / "a.wav"), np.zeros(1000, dtype="float32"), 22050)
        before = tts_core.voices_fingerprint(self.tmp)
        sf.write(str(self.tmp / "b.wav"), np.zeros(2000, dtype="float32"), 22050)
        self.assertNotEqual(before, tts_core.voices_fingerprint(self.tmp))

    def test_stable_across_calls(self):
        import numpy as np
        import soundfile as sf

        sf.write(str(self.tmp / "a.wav"), np.zeros(1000, dtype="float32"), 22050)
        self.assertEqual(
            tts_core.voices_fingerprint(self.tmp), tts_core.voices_fingerprint(self.tmp)
        )

    def test_model_fingerprint_never_raises(self):
        self.assertEqual(tts_core.model_fingerprint(object()), "unknown")


class TestHealthPayload(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = Path(tempfile.mkdtemp())

    def test_reports_loading_before_model_ready(self):
        p = tts_core.health_payload(None, "cpu", self.tmp)
        self.assertEqual(p["status"], "loading")
        self.assertFalse(p["model_loaded"])

    def test_contains_the_fields_storypipe_asked_for(self):
        p = tts_core.health_payload(object(), "cpu", self.tmp, "chatterbox-abc123")
        for field in (
            "status", "device", "model_loaded", "syntheses_since_start",
            "memory_used_mb", "model_version", "voices_version",
            "chunk_max_chars_default", "chunk_max_chars_limit",
            "max_audio_seconds_per_chunk",
        ):
            self.assertIn(field, p)
        self.assertEqual(p["model_version"], "chatterbox-abc123")
        self.assertEqual(p["chunk_max_chars_default"], 230)

    def test_declares_accepted_but_unimplemented_params(self):
        # `speed` is accepted by the OpenAI-compatible request model and does
        # nothing. Declaring it beats letting a caller infer the no-op from
        # output that never changes.
        p = tts_core.health_payload(object(), "cpu", self.tmp)
        self.assertIn("speed", p["unsupported_params"])

    def test_memory_trend_distinguishes_caching_from_leak(self):
        from unittest import mock

        tts_core.reset_counters()
        flat = {"current_mb": 3409.0, "driver_mb": 36052.0,
                "recommended_max_mb": 25559.0, "pressure": 1.41}
        with mock.patch.object(tts_core, "memory_report", return_value=flat):
            for _ in range(3):
                tts_core.note_synthesis()
                tts_core.note_memory_sample("mps")

        t = tts_core.memory_trend()
        self.assertEqual(len(t["samples"]), 3)
        # Flat live usage while the driver pool sits 10x above it: caching.
        self.assertEqual(t["current_mb_delta"], 0.0)

    def test_memory_trend_shows_growth(self):
        from unittest import mock

        tts_core.reset_counters()
        for mb in (3000.0, 3500.0, 4200.0):
            with mock.patch.object(
                tts_core, "memory_report",
                return_value={"current_mb": mb, "driver_mb": mb, "pressure": 0.2},
            ):
                tts_core.note_synthesis()
                tts_core.note_memory_sample("mps")

        t = tts_core.memory_trend()
        self.assertEqual(t["current_mb_delta"], 1200.0)

    def test_memory_trend_bounded(self):
        from unittest import mock

        tts_core.reset_counters()
        with mock.patch.object(
            tts_core, "memory_report",
            return_value={"current_mb": 1.0, "driver_mb": 1.0, "pressure": 0.1},
        ):
            for _ in range(tts_core.MEMORY_TREND_SAMPLES + 10):
                tts_core.note_memory_sample("mps")
        self.assertEqual(
            len(tts_core.memory_trend()["samples"]), tts_core.MEMORY_TREND_SAMPLES
        )

    def test_memory_trend_empty_is_safe(self):
        tts_core.reset_counters()
        t = tts_core.memory_trend()
        self.assertEqual(t["samples"], [])
        self.assertIsNone(t["current_mb_delta"])

    def test_memory_report_has_a_denominator(self):
        # A bare "memory used" number cannot drive a restart threshold: the
        # driver pool sits above live usage, and neither means anything
        # without the device ceiling to compare against.
        r = tts_core.memory_report("cpu")
        for field in ("current_mb", "driver_mb", "recommended_max_mb", "pressure"):
            self.assertIn(field, r)

    def test_memory_report_never_raises_on_unknown_device(self):
        self.assertIsInstance(tts_core.memory_report("nonsense"), dict)

    def test_health_carries_the_breakdown(self):
        p = tts_core.health_payload(object(), "cpu", self.tmp)
        self.assertIn("memory", p)
        # Back-compat: callers already reading the flat field keep working.
        self.assertIn("memory_used_mb", p)

    def test_synthesis_counter(self):
        tts_core.reset_counters()
        self.assertEqual(tts_core.syntheses_since_start(), 0)
        tts_core.note_synthesis()
        tts_core.note_synthesis()
        self.assertEqual(tts_core.syntheses_since_start(), 2)
        tts_core.reset_counters()
        self.assertEqual(tts_core.syntheses_since_start(), 0)


class _FakeConds:
    """Stands in for Conditionals: a .t3 attribute and a .gen dict."""

    def __init__(self, t3, gen):
        self.t3 = t3
        self.gen = gen


class _CountingModel:
    """Records how often the expensive embedding actually runs."""

    def __init__(self):
        self.calls = 0
        self.conds = None

    def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
        self.calls += 1
        self.conds = _FakeConds(f"t3-{exaggeration}", {"prompt": [1, 2, 3]})


class TestConditionalsCache(unittest.TestCase):
    def setUp(self):
        tts_core.clear_caches()
        self.model = _CountingModel()
        self.ident = ("/voices/alice.wav", 1234, 5678)

    def _prep(self, model=None, ident=None, **cond):
        return tts_core.prepare_conditionals_cached(
            model or self.model, Path("/tmp/alice.wav"), cond, ident or self.ident
        )

    def test_second_call_is_a_hit(self):
        self.assertFalse(self._prep(exaggeration=0.5))
        self.assertTrue(self._prep(exaggeration=0.5))
        self.assertEqual(self.model.calls, 1)

    def test_hit_still_populates_conds(self):
        self._prep(exaggeration=0.5)
        self.model.conds = None
        self._prep(exaggeration=0.5)
        self.assertIsNotNone(self.model.conds)
        self.assertEqual(self.model.conds.t3, "t3-0.5")

    def test_different_exaggeration_is_a_miss(self):
        self._prep(exaggeration=0.5)
        self._prep(exaggeration=1.2)
        self.assertEqual(self.model.calls, 2)

    def test_changed_voice_file_invalidates(self):
        # Same path, new mtime — a re-recorded voice must not serve stale audio.
        self._prep()
        self._prep(ident=("/voices/alice.wav", 1234, 9999))
        self.assertEqual(self.model.calls, 2)

    def test_different_model_does_not_share(self):
        other = _CountingModel()
        self._prep()
        self._prep(model=other)
        self.assertEqual(self.model.calls, 1)
        self.assertEqual(other.calls, 1)

    def test_mutating_conds_does_not_corrupt_the_cache(self):
        # ChatterboxTTS.generate reassigns self.conds.t3 when exaggeration
        # differs, and Conditionals.to() mutates self.gen in place. If the
        # cache handed out its own object, one request would corrupt the next.
        self._prep(exaggeration=0.5)
        self.model.conds.t3 = "MUTATED"
        self.model.conds.gen["prompt"] = "MUTATED"

        self.model.conds = None
        self._prep(exaggeration=0.5)
        self.assertEqual(self.model.conds.t3, "t3-0.5")
        self.assertEqual(self.model.conds.gen["prompt"], [1, 2, 3])

    def test_eviction_is_bounded(self):
        for i in range(tts_core.CONDS_CACHE_MAX_ENTRIES + 3):
            self._prep(ident=(f"/voices/v{i}.wav", 1, i))
        self.assertLessEqual(
            tts_core.cache_stats()["conds_entries"], tts_core.CONDS_CACHE_MAX_ENTRIES
        )

    def test_clear_caches_resets(self):
        self._prep()
        tts_core.clear_caches()
        self.assertEqual(tts_core.cache_stats()["conds_entries"], 0)
        self._prep()
        self.assertEqual(self.model.calls, 2)

    def test_stats_track_hits_and_misses(self):
        self._prep()
        self._prep()
        self._prep()
        s = tts_core.cache_stats()
        self.assertEqual(s["conds_misses"], 1)
        self.assertEqual(s["conds_hits"], 2)


class TestEnsureWavCaching(unittest.TestCase):
    def setUp(self):
        import tempfile as tf

        self.tmp = Path(tf.mkdtemp())
        self.cache = Path(tf.mkdtemp())

    def test_wav_passes_through_untouched(self):
        p = self.tmp / "a.wav"
        p.write_bytes(b"")
        self.assertEqual(tts_core.ensure_wav(p, cache_dir=self.cache), p)

    def test_conversion_is_reused_not_rewritten(self):
        import numpy as np
        import soundfile as sf

        src = self.tmp / "voice.flac"
        sf.write(str(src), np.zeros(22050, dtype="float32"), 22050)

        first = tts_core.ensure_wav(src, cache_dir=self.cache)
        self.assertTrue(first.exists())
        stamp = first.stat().st_mtime_ns

        second = tts_core.ensure_wav(src, cache_dir=self.cache)
        self.assertEqual(first, second)
        # Same file reused — not re-decoded and rewritten per request, which is
        # what leaked 6.1 GB of orphaned temp WAVs.
        self.assertEqual(stamp, second.stat().st_mtime_ns)
        self.assertEqual(len(list(self.cache.glob("*.wav"))), 1)

    def test_edited_source_produces_a_new_entry(self):
        import time

        import numpy as np
        import soundfile as sf

        src = self.tmp / "voice.flac"
        sf.write(str(src), np.zeros(22050, dtype="float32"), 22050)
        first = tts_core.ensure_wav(src, cache_dir=self.cache)

        time.sleep(0.01)
        sf.write(str(src), np.zeros(44100, dtype="float32"), 22050)
        second = tts_core.ensure_wav(src, cache_dir=self.cache)

        self.assertNotEqual(first.name, second.name)

    def test_leaves_no_partial_files(self):
        import numpy as np
        import soundfile as sf

        src = self.tmp / "voice.flac"
        sf.write(str(src), np.zeros(22050, dtype="float32"), 22050)
        tts_core.ensure_wav(src, cache_dir=self.cache)
        self.assertEqual(list(self.cache.glob(".*partial*")), [])


class _RngModel:
    """Model stub whose 'audio' is drawn from the torch RNG.

    Lets us assert seeding behaviour without loading a checkpoint: identical
    seeding must produce identical output, and per-chunk seeding must make each
    chunk depend only on its own index.
    """

    sr = 24000

    def __init__(self):
        self.conds = None
        self.seen: list = []

    def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
        self.conds = _FakeConds("t3", {})

    def generate(self, text, **kwargs):
        import torch as t

        draw = t.rand(4)
        self.seen.append((text, draw.tolist()))
        return t.zeros(1, 8)


class TestSeeding(unittest.TestCase):
    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        tts_core.clear_caches()
        self.voices = Path(tf.mkdtemp())
        sf.write(str(self.voices / "v.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)
        self.caps = ModelCapabilities(emotion=False, cfg=False)

    def _gen(self, model, text, seed):
        return tts_core.generate_audio(
            model, text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, seed=seed,
        )

    def test_seed_everything_is_reproducible(self):
        import torch as t

        tts_core.seed_everything(11)
        a = t.rand(5)
        tts_core.seed_everything(11)
        b = t.rand(5)
        self.assertTrue(t.equal(a, b))

    def test_same_seed_same_draws(self):
        m1, m2 = _RngModel(), _RngModel()
        text = "One. Two."
        self._gen(m1, text, 42)
        self._gen(m2, text, 42)
        self.assertEqual([d for _, d in m1.seen], [d for _, d in m2.seen])

    def test_different_seed_differs(self):
        m1, m2 = _RngModel(), _RngModel()
        self._gen(m1, "One. Two.", 42)
        self._gen(m2, "One. Two.", 43)
        self.assertNotEqual([d for _, d in m1.seen], [d for _, d in m2.seen])

    def test_no_seed_leaves_sampling_free(self):
        # Without a seed the core must not touch global RNG state, so two
        # calls differ. (Guards against accidentally seeding to a constant.)
        m1, m2 = _RngModel(), _RngModel()
        self._gen(m1, "One. Two.", None)
        self._gen(m2, "One. Two.", None)
        self.assertNotEqual([d for _, d in m1.seen], [d for _, d in m2.seen])

    def test_editing_last_chunk_leaves_earlier_chunks_identical(self):
        # The property that makes a seed useful for corrections. Blank lines
        # force one chunk per paragraph.
        v1 = "First para.\n\nSecond para.\n\nThird para original."
        v2 = "First para.\n\nSecond para.\n\nThird para corrected differently."
        m1, m2 = _RngModel(), _RngModel()
        self._gen(m1, v1, 777)
        self._gen(m2, v2, 777)

        self.assertEqual(len(m1.seen), 3)
        # Chunks 0 and 1: same text, same derived seed -> same draws.
        self.assertEqual(m1.seen[0], m2.seen[0])
        self.assertEqual(m1.seen[1], m2.seen[1])
        # Chunk 2: different text.
        self.assertNotEqual(m1.seen[2][0], m2.seen[2][0])

    def test_each_chunk_gets_a_distinct_seed(self):
        # A single seed for the whole call would make chunk N depend on how
        # much RNG chunks 1..N-1 consumed.
        m = _RngModel()
        self._gen(m, "Alpha.\n\nAlpha.\n\nAlpha.", 5)
        draws = [d for _, d in m.seen]
        self.assertEqual(len(draws), 3)
        # Same text in every chunk, but different derived seeds -> different draws.
        self.assertNotEqual(draws[0], draws[1])
        self.assertNotEqual(draws[1], draws[2])


class TestInterChunkSilence(unittest.TestCase):
    """Callers with punctuation-aware gap logic need to opt out of ours."""

    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        tts_core.clear_caches()
        self.voices = Path(tf.mkdtemp())
        sf.write(str(self.voices / "v.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)
        self.caps = ModelCapabilities(emotion=False, cfg=False)
        self.text = "One.\n\nTwo.\n\nThree."

    def _len(self, gap):
        m = _RngModel()
        a = tts_core.generate_audio(
            m, self.text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, seed=1, inter_chunk_silence=gap,
        )
        return len(a), len(m.seen)

    def test_zero_gap_butt_joins_chunks(self):
        # 3 chunks x 8 samples of stub audio, no padding at all.
        total, chunks = self._len(0.0)
        self.assertEqual(chunks, 3)
        self.assertEqual(total, 24)

    def test_default_gap_applied_when_omitted(self):
        m = _RngModel()
        a = tts_core.generate_audio(
            m, self.text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, seed=1,
        )
        expected_gap = int(m.sr * tts_core.INTER_CHUNK_SILENCE_SEC)
        self.assertEqual(len(a), 24 + 2 * expected_gap)

    def test_larger_gap_grows_output(self):
        self.assertGreater(self._len(1.0)[0], self._len(0.5)[0])

    def test_negative_clamped_to_zero(self):
        self.assertEqual(self._len(-3.0)[0], 24)

    def test_absurd_gap_clamped_to_limit(self):
        capped, _ = self._len(9999.0)
        limit = int(_RngModel.sr * tts_core.MAX_INTER_CHUNK_SILENCE_SEC)
        self.assertEqual(capped, 24 + 2 * limit)

    def test_reported_in_health(self):
        p = tts_core.health_payload(object(), "cpu", self.voices)
        self.assertEqual(p["inter_chunk_silence_default"], 0.35)
        self.assertIn("inter_chunk_silence_limit", p)


class _LongChunkModel(_RngModel):
    """Returns audio of a caller-chosen duration, to exercise the ceiling."""

    def __init__(self, seconds):
        super().__init__()
        self.seconds = seconds

    def generate(self, text, **kwargs):
        import torch as t

        super().generate(text, **kwargs)
        return t.zeros(1, int(self.sr * self.seconds))


class TestTruncationDetection(unittest.TestCase):
    """A truncated chunk is still audible, so no downstream check can catch it."""

    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        tts_core.clear_caches()
        self.voices = Path(tf.mkdtemp())
        sf.write(str(self.voices / "v.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)
        self.caps = ModelCapabilities(emotion=False, cfg=False)

    def _run(self, seconds, warnings=None):
        return tts_core.generate_audio(
            _LongChunkModel(seconds), "Only one chunk here.", "v", self.voices, "v",
            "cpu", capabilities=self.caps, warnings_out=warnings,
        )

    # Derived from the constants so a re-measured ceiling cannot silently rot
    # these thresholds out from under the tests.
    @property
    def warn_at(self):
        return tts_core.MAX_AUDIO_SECONDS_PER_CHUNK * tts_core.CHUNK_TRUNCATION_WARN_RATIO

    def test_normal_duration_is_silent(self):
        w = []
        self._run(self.warn_at - 5.0, w)
        self.assertEqual(w, [])

    def test_near_ceiling_warns_without_failing(self):
        w = []
        seconds = self.warn_at + 1.0
        self._run(seconds, w)
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]["code"], "chunk_near_ceiling")
        self.assertEqual(w[0]["index"], 0)
        self.assertAlmostEqual(w[0]["seconds"], seconds, places=1)
        self.assertIn("text", w[0])

    def test_at_plateau_raises(self):
        with self.assertRaises(tts_core.ChunkTruncatedError) as ctx:
            self._run(tts_core.CHUNK_TRUNCATION_ERROR_SECONDS + 0.5)
        self.assertIn("truncated", str(ctx.exception).lower())
        self.assertIn("Only one chunk here.", str(ctx.exception))

    def test_legitimate_max_chunk_never_trips_the_error(self):
        # The aggressive error threshold is only safe because the chunk cap
        # keeps honest chunks near 30s. If someone raises MAX_CHUNK_MAX_CHARS
        # without re-measuring, this is the test that should stop them.
        longest_honest_seconds = (
            tts_core.MAX_CHUNK_MAX_CHARS * tts_core._TOKENS_PER_CHAR
        ) / 22.3
        self.assertLess(
            longest_honest_seconds,
            tts_core.CHUNK_TRUNCATION_ERROR_SECONDS,
            "chunk cap allows a legitimate chunk long enough to trip the "
            "truncation error — re-measure before raising MAX_CHUNK_MAX_CHARS",
        )

    def test_truncation_maps_to_422_with_code(self):
        from api.core.http_errors import ERROR_HEADER, as_http_exception

        exc = tts_core.ChunkTruncatedError(2, 5, 39.8, "some text")
        http = as_http_exception(exc)
        self.assertEqual(http.status_code, 422)
        self.assertEqual(http.headers[ERROR_HEADER], "chunk_truncated")
        self.assertIn("3/5", str(exc))

    def test_warnings_out_optional(self):
        # Callers that do not pass a list must not crash on a near-ceiling chunk.
        self._run(33.0, None)

    def test_high_pressure_is_not_a_warning(self):
        # Measured: pressure sits at 1.41 across consecutive HEALTHY
        # chunk-length renders. Warning on it would abort every scene-level
        # render. This test exists to stop that idea coming back.
        from unittest import mock

        steady = {"pressure": 1.41, "driver_mb": 36052.0,
                  "current_mb": 3409.0, "recommended_max_mb": 25559.0}
        w = []
        with mock.patch.object(tts_core, "memory_report", return_value=steady):
            self._run(5.0, w)
        self.assertEqual(w, [], "pressure must not raise a warning on its own")

    def test_header_value_is_parseable(self):
        from api.core.http_errors import warning_header_value

        self.assertIsNone(warning_header_value([]))
        v = warning_header_value([
            {"code": "chunk_near_ceiling", "index": 3, "seconds": 33.1},
        ])
        self.assertEqual(v, "chunk_near_ceiling;index=3;seconds=33.1")

    def test_warning_rides_every_response_format(self):
        # The mp3 branch and the pydub fallback must carry it too — an omitted
        # warning on one branch is a silent truncation for whoever hits it.
        import numpy as np

        from api.core.http_errors import WARNING_HEADER
        from api.core.responses import audio_response

        w = [{"code": "chunk_near_ceiling", "index": 0, "seconds": 33.0}]
        audio = np.zeros(2400, dtype="float32")
        for fmt in ("wav", "pcm", "mp3", "opus", "weird"):
            r = audio_response(audio, 24000, fmt, w)
            self.assertIn(WARNING_HEADER, r.headers, fmt)

    def test_no_header_when_clean(self):
        import numpy as np

        from api.core.http_errors import WARNING_HEADER
        from api.core.responses import audio_response

        r = audio_response(np.zeros(2400, dtype="float32"), 24000, "wav", [])
        self.assertNotIn(WARNING_HEADER, r.headers)


class TestSegmentTimestamps(unittest.TestCase):
    """The invariants storypipe said they would code against."""

    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        tts_core.clear_caches()
        self.voices = Path(tf.mkdtemp())
        sf.write(str(self.voices / "v.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)
        self.caps = ModelCapabilities(emotion=False, cfg=False)
        self.text = "First para here.\n\nSecond para here.\n\nThird para here."

    def _run(self, gap=None, seconds=2.0):
        segs: list = []
        model = _LongChunkModel(seconds)
        audio = tts_core.generate_audio(
            model, self.text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, seed=1, inter_chunk_silence=gap,
            segments_out=segs,
        )
        return audio, segs, model.sr

    def test_one_segment_per_chunk(self):
        _, segs, _ = self._run()
        self.assertEqual(len(segs), 3)

    def test_starts_at_zero(self):
        _, segs, _ = self._run()
        self.assertEqual(segs[0]["start"], 0.0)

    def test_monotonic_and_non_overlapping(self):
        _, segs, _ = self._run(gap=0.35)
        for a, b in zip(segs, segs[1:]):
            self.assertLess(a["start"], a["end"])
            self.assertGreaterEqual(b["start"], a["end"])

    def test_last_end_equals_audio_duration(self):
        audio, segs, sr = self._run(gap=0.35)
        self.assertAlmostEqual(segs[-1]["end"], len(audio) / sr, places=3)

    def test_silence_falls_between_segments_not_inside(self):
        gap = 0.5
        _, segs, _ = self._run(gap=gap)
        for a, b in zip(segs, segs[1:]):
            self.assertAlmostEqual(b["start"] - a["end"], gap, places=3)
        # Each segment covers only its own speech.
        for s in segs:
            self.assertAlmostEqual(s["end"] - s["start"], 2.0, places=3)

    def test_zero_gap_makes_segments_abut_exactly(self):
        _, segs, _ = self._run(gap=0.0)
        for a, b in zip(segs, segs[1:]):
            self.assertEqual(b["start"], a["end"])

    def test_text_is_the_exact_chunk_not_normalized(self):
        # punc_norm inside generate() capitalises and rewrites punctuation, so
        # returning the spoken form would break the caller's caption join.
        text = "first, with lower case.\n\nand: a colon here."
        segs: list = []
        tts_core.generate_audio(
            _LongChunkModel(1.0), text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, segments_out=segs,
        )
        self.assertEqual(segs[0]["text"], "first, with lower case.")
        self.assertEqual(segs[1]["text"], "and: a colon here.")

    def test_segments_omitted_when_not_requested(self):
        model = _LongChunkModel(1.0)
        tts_core.generate_audio(
            model, self.text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, segments_out=None,
        )  # must not raise

    def test_chunk_max_chars_changes_segmentation(self):
        long_text = " ".join(f"Sentence number {i} is here." for i in range(30))
        few: list = []
        many: list = []
        tts_core.generate_audio(
            _LongChunkModel(0.5), long_text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, max_chars=450, segments_out=few,
        )
        tts_core.generate_audio(
            _LongChunkModel(0.5), long_text, "v", self.voices, "v", "cpu",
            capabilities=self.caps, max_chars=100, segments_out=many,
        )
        self.assertLess(len(few), len(many))

    def test_chunk_max_chars_clamped_to_server_limit(self):
        segs: list = []
        tts_core.generate_audio(
            _LongChunkModel(0.5), "A short line.", "v", self.voices, "v", "cpu",
            capabilities=self.caps, max_chars=99999, segments_out=segs,
        )
        self.assertEqual(len(segs), 1)


class TestTimestampedEnvelope(unittest.TestCase):
    def test_envelope_shape(self):
        import base64

        import numpy as np

        from api.core.responses import timestamped_response

        audio = np.zeros(2400, dtype="float32")
        segs = [{"text": "hi", "start": 0.0, "end": 0.1}]
        body = timestamped_response(audio, 24000, segs)
        self.assertEqual(body["sample_rate"], 24000)
        self.assertEqual(body["segments"], segs)
        self.assertNotIn("warnings", body)
        # audio must be valid base64 of a real WAV
        raw = base64.b64decode(body["audio"])
        self.assertTrue(raw.startswith(b"RIFF"))

    def test_warnings_included_when_present(self):
        import numpy as np

        from api.core.responses import timestamped_response

        w = [{"code": "chunk_near_ceiling", "index": 0, "seconds": 34.0}]
        body = timestamped_response(np.zeros(240, dtype="float32"), 24000, [], warnings=w)
        self.assertEqual(body["warnings"], w)


class TestResetModel(unittest.TestCase):
    def test_release_runs_before_reload(self):
        order = []
        tts_core.reset_model(
            "cpu",
            release=lambda: order.append("release"),
            reload=lambda: (order.append("reload"), object())[1],
        )
        self.assertEqual(order, ["release", "reload"])

    def test_clears_caches_and_counters(self):
        tts_core.clear_caches()
        tts_core.note_synthesis()
        model = _CountingModel()
        tts_core.prepare_conditionals_cached(
            model, Path("/tmp/a.wav"), {}, ("/v/a.wav", 1, 2)
        )
        self.assertEqual(tts_core.cache_stats()["conds_entries"], 1)

        tts_core.reset_model("cpu", release=lambda: None, reload=lambda: object())

        self.assertEqual(tts_core.cache_stats()["conds_entries"], 0)
        self.assertEqual(tts_core.syntheses_since_start(), 0)

    def _reset_with(self, reports):
        """Run reset_model against a scripted sequence of memory_report values."""
        from unittest import mock

        it = iter(reports)
        with mock.patch.object(tts_core, "memory_report", side_effect=lambda d: next(it)):
            return tts_core.reset_model(
                "mps", release=lambda: None, reload=lambda: object()
            )

    def test_driver_pool_retained_is_not_a_failure(self):
        # Measured at chunk length: reset freed 2568 MB of a 36,092 MB pool
        # (7%) while live memory returned to baseline. The old implementation
        # called the 7% a success for the wrong reason; the new one must call
        # it a success for the right one, and say the pool was retained.
        r = self._reset_with([
            {"current_mb": 3413.0, "driver_mb": 36092.1},   # before
            {"current_mb": 120.0, "driver_mb": 33524.1},    # at release
            {"current_mb": 3044.0, "driver_mb": 34422.1},   # after reload
        ])
        self.assertTrue(r["reclaimed"])
        self.assertEqual(r["current_freed_mb"], 3293.0)
        self.assertIsNotNone(r["note"])
        self.assertIn("driver pool", r["note"].lower())

    def test_retained_references_are_a_failure(self):
        # Live memory barely moves => release() missed a reference. This is the
        # case that must report false, and it is the one the old driver-based
        # check could never detect at chunk length.
        r = self._reset_with([
            {"current_mb": 3413.0, "driver_mb": 36092.1},
            {"current_mb": 3400.0, "driver_mb": 33524.1},   # nothing freed
            {"current_mb": 3402.0, "driver_mb": 34422.1},
        ])
        self.assertFalse(r["reclaimed"])
        self.assertIn("reference", r["note"].lower())
        self.assertIn("restart", r["note"].lower())

    def test_clean_release_needs_no_note(self):
        r = self._reset_with([
            {"current_mb": 3400.0, "driver_mb": 5000.0},
            {"current_mb": 100.0, "driver_mb": 1000.0},     # pool freed too
            {"current_mb": 3400.0, "driver_mb": 5000.0},
        ])
        self.assertTrue(r["reclaimed"])
        self.assertIsNone(r["note"])

    def test_back_compat_field_names_survive(self):
        r = self._reset_with([
            {"current_mb": 3413.0, "driver_mb": 36092.1},
            {"current_mb": 120.0, "driver_mb": 33524.1},
            {"current_mb": 3044.0, "driver_mb": 34422.1},
        ])
        self.assertEqual(r["memory_before_mb"], 36092.1)
        self.assertEqual(r["freed_mb"], 2568.0)

    def test_reload_failure_propagates(self):
        def boom():
            raise RuntimeError("checkpoint missing")

        with self.assertRaises(RuntimeError):
            tts_core.reset_model("cpu", release=lambda: None, reload=boom)

    def test_reload_oom_maps_to_503(self):
        from api.core.http_errors import as_http_exception

        def boom():
            raise RuntimeError("MPS backend out of memory")

        try:
            tts_core.reset_model("cpu", release=lambda: None, reload=boom)
        except Exception as exc:
            self.assertEqual(as_http_exception(exc).status_code, 503)
        else:
            self.fail("expected reload failure to propagate")


class TestAllocatorCeiling(unittest.TestCase):
    """The allocator's heap ceiling, which is set at launch or not at all.

    What these pin down cost a render a ~150x slowdown on 2026-08-16 and read as
    a hung server. Nothing was wrong with the model, the request or the machine:
    PyTorch's default high-watermark ratio of 1.7 let the MPS allocator reserve
    up to 42 GB on a 32 GB Mac, scene-length chunks took it to 36 GB on the
    first call, and the OS paged the difference into a swap file that then had
    500 MB left. It stayed invisible because the one number that explains it —
    the ratio — was never reported anywhere.
    """

    def tearDown(self):
        os.environ.pop("PYTORCH_MPS_HIGH_WATERMARK_RATIO", None)
        os.environ.pop("PYTORCH_MPS_LOW_WATERMARK_RATIO", None)

    def test_unset_reports_pytorch_default_rather_than_none(self):
        # "Not configured" is not "no ceiling in play" — it is 1.7, and
        # reporting None would hide exactly the case that caused the incident.
        os.environ.pop("PYTORCH_MPS_HIGH_WATERMARK_RATIO", None)
        self.assertEqual(tts_core.high_watermark_ratio(), 1.7)

    def test_reads_the_environment_the_allocator_read(self):
        os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.7"
        self.assertEqual(tts_core.high_watermark_ratio(), 0.7)

    def test_unparseable_is_none_not_a_crash(self):
        os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "seven tenths"
        self.assertIsNone(tts_core.high_watermark_ratio())

    def test_memory_report_carries_the_ceiling(self):
        os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.7"
        self.assertEqual(tts_core.memory_report("cpu")["high_watermark_ratio"], 0.7)

    def test_memory_report_carries_both_watermarks(self):
        # Both, because they only mean anything as a pair — see the launcher.
        report = tts_core.memory_report("cpu")
        self.assertIn("high_watermark_ratio", report)
        self.assertIn("low_watermark_ratio", report)

    def _launcher_ratio(self, name: str) -> float:
        launcher = (Path(__file__).resolve().parents[1] / "start_api_server.sh").read_text()
        line = next(
            (ln for ln in launcher.splitlines()
             if ln.strip().startswith(f"export {name}=")),
            None,
        )
        self.assertIsNotNone(line, f"start_api_server.sh must set {name}")
        # Overridable without editing the file, so a machine with more memory
        # is not stuck with this one's ceiling.
        self.assertIn(f"${{{name}:-", line)
        return float(line.split(":-", 1)[1].split("}", 1)[0])

    def test_launcher_caps_the_heap_below_the_device_recommendation(self):
        # The fix has to live in the launcher: the allocator reads the variables
        # once, at init, so setting them anywhere else is a no-op.
        self.assertLess(self._launcher_ratio("PYTORCH_MPS_HIGH_WATERMARK_RATIO"), 1.0)

    def test_launcher_lowers_the_low_watermark_with_it(self):
        """Lowering only the high watermark does not cap anything — it stops the
        server from booting.

        Measured 2026-08-16 on torch 2.6.0: with the high ratio at 0.05 and the
        low one left at its 1.4 default, the first `torch.mps` call raises
        `RuntimeError: invalid low watermark ratio 1.4`. With both set, the
        allocator stops dead at the ceiling (1.00 GB pool against a 1.25 GB cap)
        and raises a normal MPS OOM, which is the recoverable case.
        """
        low = self._launcher_ratio("PYTORCH_MPS_LOW_WATERMARK_RATIO")
        high = self._launcher_ratio("PYTORCH_MPS_HIGH_WATERMARK_RATIO")
        self.assertLessEqual(low, high)


class TestReclaimAfterRender(unittest.TestCase):
    """Live usage must not start each request from the last one's high-water."""

    def setUp(self):
        import tempfile as tf

        import numpy as np
        import soundfile as sf

        tts_core.clear_caches()
        self.voices = Path(tf.mkdtemp())
        sf.write(str(self.voices / "v.wav"), np.zeros(22050 * 8, dtype="float32"), 22050)

    def test_generate_audio_reclaims_when_the_render_is_done(self):
        # The per-chunk empty_cache() runs while that chunk's tensors are still
        # referenced, so it can only return what nothing is holding.
        calls: list = []
        original = tts_core.reclaim_memory
        tts_core.reclaim_memory = calls.append
        try:
            tts_core.generate_audio(
                _LongChunkModel(1.0), "One two three.", "v", self.voices, "v", "cpu",
                capabilities=ModelCapabilities(emotion=False, cfg=False),
            )
        finally:
            tts_core.reclaim_memory = original
        self.assertEqual(calls, ["cpu"])


if __name__ == "__main__":
    unittest.main()
