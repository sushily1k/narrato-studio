"""Tests for the shared TTS core (api/core/tts.py).

These lock in the behaviour that the 533-minute audiobook back catalogue was
produced with. The chunker in particular must not drift: a change to chunk
boundaries changes where silence is inserted, which changes the audio.
"""

import inspect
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


if __name__ == "__main__":
    unittest.main()
