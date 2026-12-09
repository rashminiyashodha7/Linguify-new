import os
import threading
import whisper

# a disfluent example prompt makes Whisper keep fillers ("um", "uh") instead of
# silently removing them, so fluency evidence survives transcription (thesis 7.5.4)
FILLER_PROMPT = "Umm, let me think, like, hmm... Okay, uh, here's what I, I think."
LOW_CONFIDENCE = 0.5  # a word Whisper itself is unsure of
# Optional: add the question's wording to the prompt, so topic words (place names, "WhatsApp") are recognised.
# Off by default until whisper_benchmark.py --prompts filler,context shows a lower WER on learner recordings.
CONTEXT_PROMPT = os.getenv("WHISPER_CONTEXT_PROMPT", "off").lower() in ("1", "on", "true", "yes")


def build_prompt(context=None, use_context=None):
    use = CONTEXT_PROMPT if use_context is None else use_context
    if use and context:
        topic = " ".join(str(context).replace("|", " ").split())[:300]
        return f"{topic} {FILLER_PROMPT}"
    return FILLER_PROMPT


class TranscriptionService:
    """Loads the Whisper model once and shares it between requests (it was reloaded for every answer,
    which cost several seconds each time). Whisper is not thread-safe, so one transcription runs at a time."""

    def __init__(self):
        self.model_type = os.getenv("WHISPER_MODEL", "base")
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):
        if self._model is None:
            self._model = whisper.load_model(self.model_type)
        return self._model

    def transcribe(self, file_path):
        return self.transcribe_detailed(file_path)["text"]

    def transcribe_detailed(self, file_path, context=None):
        """returns the text, word timings (for the fluency metrics) and Whisper's word confidences.
        context: the question, used in the prompt only when WHISPER_CONTEXT_PROMPT is on."""
        prompt = build_prompt(context)
        # the audio is decoded once (16 kHz mono) and used both for recognition and for word loudness
        audio = whisper.load_audio(file_path)
        with self._lock:
            result = self._get_model().transcribe(
                audio,
                fp16=False,
                condition_on_previous_text=False,
                word_timestamps=True,
                initial_prompt=prompt,
                language="en",
                temperature=0.0,
            )
        words = [{"word": w["word"].strip(), "start": w["start"], "end": w["end"],
                  "probability": round(float(w.get("probability", 0.0)), 3)}
                 for seg in result.get("segments", []) for w in seg.get("words", [])]
        add_loudness(words, audio)
        return {"text": result["text"].strip(), "words": words, "asr_model": f"whisper-{self.model_type}",
                "asr_prompt": "context" if prompt != FILLER_PROMPT else "filler"}


def add_loudness(words, audio, rate=16000):
    """Adds each word's loudness in dB (RMS over the word's time span), used for the stress measure of the
    pronunciation estimate. Silent or too-short spans get None."""
    import numpy as np
    for w in words:
        a, b = int(max(0.0, w["start"]) * rate), int(max(0.0, w["end"]) * rate)
        seg = audio[a:b]
        if len(seg) < rate // 50:  # under 20 ms
            w["db"] = None
            continue
        rms = float(np.sqrt(np.mean(np.square(seg.astype("float64")))))
        w["db"] = round(float(20 * np.log10(rms)), 2) if rms > 1e-5 else None
    return words


def intelligibility_indicator(words):
    """EXPERIMENTAL, not part of the score. How confidently the recogniser understood the speech:
    the mean word confidence and the share of words it was unsure of. Low values can come from
    pronunciation, but also from noise, the microphone or an accent the model knows less well,
    so it is shown as an indicator only, to be validated against teacher pronunciation ratings."""
    probs = [w["probability"] for w in words if w.get("word")]
    if len(probs) < 10:
        return None
    mean = sum(probs) / len(probs)
    unsure = sum(p < LOW_CONFIDENCE for p in probs) / len(probs)
    label = "clear" if mean >= 0.85 and unsure <= 0.1 else "mostly clear" if mean >= 0.7 else "often unclear"
    return {"mean_word_confidence": round(mean, 3), "unsure_word_share": round(unsure, 3), "label": label,
            "experimental": True,
            "note": "Speech-recognition confidence, not a pronunciation score. Noise, the microphone and accent also affect it."}
