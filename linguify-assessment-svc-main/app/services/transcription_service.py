import os
import threading
import whisper

# a disfluent example prompt makes Whisper keep fillers ("um", "uh") instead of
# silently removing them, so fluency evidence survives transcription (thesis 7.5.4)
FILLER_PROMPT = "Umm, let me think, like, hmm... Okay, uh, here's what I, I think."
LOW_CONFIDENCE = 0.5  # a word Whisper itself is unsure of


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

    def transcribe_detailed(self, file_path):
        """returns the text, word timings (for the fluency metrics) and Whisper's word confidences."""
        with self._lock:
            result = self._get_model().transcribe(
                file_path,
                fp16=False,
                condition_on_previous_text=False,
                word_timestamps=True,
                initial_prompt=FILLER_PROMPT,
                language="en",
                temperature=0.0,
            )
        words = [{"word": w["word"].strip(), "start": w["start"], "end": w["end"],
                  "probability": round(float(w.get("probability", 0.0)), 3)}
                 for seg in result.get("segments", []) for w in seg.get("words", [])]
        return {"text": result["text"].strip(), "words": words, "asr_model": f"whisper-{self.model_type}"}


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
