"""
whisper_refiner.py
Makes transcripts accurate for any English accent (Indian, Pakistani, British, ...).

Apple's recognizer gives instant, word-by-word text. As soon as each sentence
ends, this module re-transcribes that sentence's audio with OpenAI's Whisper
(large-v3-turbo, running locally on the Mac's GPU through MLX) and the app
swaps in the corrected sentence. Whisper is far more robust to accents and
technical vocabulary; output is always English.

Nothing to configure. On first launch the model (~1.6 GB) downloads in the
background; Apple's text is used on its own until it is ready.
"""

import queue
import threading
import time

from PyObjCTools import AppHelper

WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo"
TARGET_RATE = 16000
MIN_SECONDS = 0.4
MAX_SECONDS = 120.0
MAX_BACKLOG = 4

# Phrases Whisper sometimes invents on silence or noise.
_HALLUCINATIONS = {
    "thank you", "thank you.", "thanks for watching", "thanks for watching!",
    "thank you for watching", "you", "bye", "bye.", "okay", "so",
    "subtitles by the amara.org community", "please subscribe",
}

# kAudioFormatFlag values
_FLAG_IS_FLOAT = 1
_FLAG_NON_INTERLEAVED = 1 << 5


class WhisperRefiner:
    def __init__(self, vocabulary=None):
        self.available = False   # library imported: start buffering audio
        self.ready = False       # model loaded: refine segments
        self._np = None
        self._whisper = None
        self._jobs = queue.Queue()
        terms = [t for t in (vocabulary or []) if t][:40]
        # A short prompt in the right style nudges spelling of technical terms.
        self._prompt = ("Technical job interview. " + ", ".join(terms) + ".") if terms else None
        threading.Thread(target=self._run, name="overai-whisper", daemon=True).start()

    # ------------------------------------------------------------------

    def submit(self, segment_id, session, chunks, audio_format, apple_text, callback):
        """Queue one finished sentence. callback(segment_id, session, text) runs on the main thread."""
        if not self.ready or not chunks or audio_format is None:
            return
        # If the Mac falls behind, drop the oldest pending sentences.
        while self._jobs.qsize() >= MAX_BACKLOG:
            try:
                self._jobs.get_nowait()
            except queue.Empty:
                break
        self._jobs.put((segment_id, session, chunks, audio_format, apple_text, callback))

    # ------------------------------------------------------------------

    def _run(self):
        try:
            import numpy as np
            import mlx_whisper
        except Exception as e:
            print("ℹ️  [WHISPER] Accuracy upgrade not installed - using Apple's recognizer only.")
            print("   Install once with:  pip install mlx-whisper   (Apple Silicon Macs)")
            print(f"   ({e})")
            return
        self._np = np
        self._whisper = mlx_whisper
        self.available = True

        print("⏳ [WHISPER] Loading accuracy model (first launch downloads ~1.6 GB in the background;")
        print("   live transcription keeps working with Apple's recognizer meanwhile)...")
        try:
            t0 = time.time()
            mlx_whisper.transcribe(
                np.zeros(TARGET_RATE, dtype=np.float32),
                path_or_hf_repo=WHISPER_MODEL, language="en", verbose=None,
            )
            print(f"✅ [WHISPER] Ready ({time.time() - t0:.0f}s) - sentences are now auto-corrected for any accent.")
        except Exception as e:
            print(f"⚠️  [WHISPER] Could not load the model: {e}")
            print("   Continuing with Apple's recognizer only.")
            self.available = False
            return
        self.ready = True

        while True:
            job = self._jobs.get()
            if job is None:
                return
            try:
                self._process(*job)
            except Exception as e:
                print(f"[WHISPER] Skipped a sentence: {e}")

    def _process(self, segment_id, session, chunks, audio_format, apple_text, callback):
        np = self._np
        audio = self._to_float32_16k(chunks, audio_format)
        if audio is None:
            return
        seconds = len(audio) / TARGET_RATE
        if seconds < MIN_SECONDS or seconds > MAX_SECONDS:
            return
        if float(np.sqrt(np.mean(audio * audio))) < 1e-4:  # silence
            return

        t0 = time.time()
        result = self._whisper.transcribe(
            audio,
            path_or_hf_repo=WHISPER_MODEL,
            language="en",             # always English output, whatever the accent
            task="transcribe",
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt=self._prompt,
            no_speech_threshold=0.6,
            verbose=None,
        )
        pieces = []
        for seg in result.get("segments", []):
            if seg.get("no_speech_prob", 0) > 0.6 and seg.get("avg_logprob", 0) < -1.0:
                continue
            pieces.append(seg.get("text", "").strip())
        text = " ".join(p for p in pieces if p).strip()
        if not text:
            return
        if text.lower().strip(" .!?,") in {h.strip(" .!?,") for h in _HALLUCINATIONS} \
                and text.lower() not in (apple_text or "").lower():
            return
        print(f"✨ [WHISPER] {time.time() - t0:.1f}s: {text}")
        AppHelper.callAfter(callback, segment_id, session, text)

    def _to_float32_16k(self, chunks, audio_format):
        np = self._np
        rate, channels, flags, bits = audio_format
        raw = b"".join(chunks)
        if not raw:
            return None
        if flags & _FLAG_IS_FLOAT and bits == 32:
            data = np.frombuffer(raw, dtype=np.float32)
        elif bits == 16:
            data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            return None
        channels = max(1, int(channels))
        if channels > 1:
            if flags & _FLAG_NON_INTERLEAVED:
                # Each buffer holds channel 0 then channel 1...; chunks were
                # joined, so take channel 0 from every chunk instead.
                per = []
                for c in chunks:
                    arr = np.frombuffer(c, dtype=np.float32) if (flags & _FLAG_IS_FLOAT) else \
                        np.frombuffer(c, dtype=np.int16).astype(np.float32) / 32768.0
                    per.append(arr[: len(arr) // channels])
                data = np.concatenate(per) if per else data
            else:
                data = data[: len(data) - len(data) % channels].reshape(-1, channels).mean(axis=1)
        data = np.ascontiguousarray(data, dtype=np.float32)
        if rate and abs(rate - TARGET_RATE) > 1:
            n_out = int(len(data) * TARGET_RATE / rate)
            if n_out <= 0:
                return None
            x_old = np.linspace(0.0, 1.0, num=len(data), endpoint=False)
            x_new = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
            data = np.interp(x_new, x_old, data).astype(np.float32)
        return data
