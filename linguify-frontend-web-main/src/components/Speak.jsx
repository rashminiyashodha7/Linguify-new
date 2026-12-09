import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Volume2, Square, Gauge } from 'lucide-react';
import { useI18n } from '../i18n';

// Read English aloud with the browser's own speech synthesis (Web Speech API: no cost, no data leaves the device
// beyond what the browser's voice needs). The text is spoken sentence by sentence, which keeps long answers from
// being cut off in Chrome and lets the current sentence be highlighted, as in Google Translate's speaker button.
const synth = typeof window !== 'undefined' ? window.speechSynthesis : null;
const PREF = 'linguify.tts';
const SENTENCES = /[^.!?]+[.!?]+["')\]]*\s*|[^.!?]+$/g;
// clear, natural voices first where the browser has them
const PREFERRED = {
  'en-GB': ['Google UK English Female', 'Microsoft Sonia', 'Microsoft Libby', 'Serena', 'Kate', 'Daniel', 'Google UK English Male'],
  'en-US': ['Google US English', 'Microsoft Aria', 'Microsoft Jenny', 'Samantha', 'Microsoft Guy', 'Alex'],
};

function prefs() {
  try { return { rate: 1, accent: 'en-GB', ...JSON.parse(localStorage.getItem(PREF) || '{}') }; } catch { return { rate: 1, accent: 'en-GB' }; }
}

function pickVoice(accent) {
  const voices = synth?.getVoices() || [];
  for (const name of PREFERRED[accent] || []) {
    const v = voices.find((x) => x.name.startsWith(name));
    if (v) return v;
  }
  return voices.find((v) => v.lang === accent) || voices.find((v) => v.lang?.startsWith('en')) || null;
}

export const ttsSupported = () => Boolean(synth && typeof window.SpeechSynthesisUtterance !== 'undefined');

let current = null; // id of what is playing, so starting one stops the others

/** speak(id, sentences, {onSentence, onEnd}) */
function speak(id, sentences, { onSentence, onEnd }) {
  synth.cancel();
  current = id;
  window.dispatchEvent(new CustomEvent('linguify:tts', { detail: id }));
  const { rate, accent } = prefs();
  const voice = pickVoice(accent);
  sentences.forEach((s, i) => {
    const u = new SpeechSynthesisUtterance(s);
    u.lang = voice?.lang || accent;
    if (voice) u.voice = voice;
    u.rate = rate;
    u.onstart = () => current === id && onSentence?.(i);
    if (i === sentences.length - 1) u.onend = () => { if (current === id) { current = null; onEnd?.(); } };
    u.onerror = () => { if (current === id && i === sentences.length - 1) { current = null; onEnd?.(); } };
    synth.speak(u);
  });
}

function useSpeaker(id) {
  const [playing, setPlaying] = useState(false);
  const [sentence, setSentence] = useState(-1);
  useEffect(() => {
    const other = (e) => { if (e.detail !== id) { setPlaying(false); setSentence(-1); } };
    window.addEventListener('linguify:tts', other);
    return () => {
      window.removeEventListener('linguify:tts', other);
      if (current === id) { synth?.cancel(); current = null; }
    };
  }, [id]);
  const start = (sentences) => {
    setPlaying(true);
    speak(id, sentences, { onSentence: setSentence, onEnd: () => { setPlaying(false); setSentence(-1); } });
  };
  const stop = () => { synth?.cancel(); current = null; setPlaying(false); setSentence(-1); };
  return { playing, sentence, start, stop };
}

let seq = 0;
const useId = () => useRef(`tts-${++seq}`).current;

/** A small speaker button for a word, phrase or example sentence. */
export function SpeakButton({ text, label, className = '' }) {
  const { t } = useI18n();
  const id = useId();
  const { playing, start, stop } = useSpeaker(id);
  if (!ttsSupported() || !text) return null;
  return (
    <button type="button" onClick={() => (playing ? stop() : start([text]))}
      className={`inline-grid h-7 w-7 shrink-0 place-items-center rounded-full text-slate-500 transition hover:bg-brand-50 hover:text-brand-700 ${playing ? 'bg-brand-100 text-brand-700' : ''} ${className}`}
      aria-label={playing ? t('tts.stop') : (label || t('tts.listen'))} title={playing ? t('tts.stop') : (label || t('tts.listen'))}>
      {playing ? <Square size={13} fill="currentColor" /> : <Volume2 size={16} />}
    </button>
  );
}

/** A passage the learner can listen to: a play/stop button, slower speed and UK/US accent, and the sentence being
 *  read is highlighted. */
export function SpeakableText({ text, className = '', compact = false }) {
  const { t } = useI18n();
  const id = useId();
  const { playing, sentence, start, stop } = useSpeaker(id);
  const [p, setP] = useState(prefs);
  const sentences = useMemo(() => (String(text || '').match(SENTENCES) || []).map((s) => s), [text]);
  const save = (next) => {
    const v = { ...p, ...next };
    setP(v);
    localStorage.setItem(PREF, JSON.stringify(v));
    if (playing) { stop(); setTimeout(() => start(sentences.map((s) => s.trim())), 50); }
  };
  useEffect(() => { synth?.getVoices(); }, []); // some browsers load voices on first request
  const supported = ttsSupported();
  return (
    <div>
      {supported && (
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => (playing ? stop() : start(sentences.map((s) => s.trim()).filter(Boolean)))}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-semibold transition ${playing ? 'bg-brand-600 text-white' : 'bg-white text-brand-700 ring-1 ring-brand-200 hover:bg-brand-50'}`}
            aria-pressed={playing}>
            {playing ? <Square size={13} fill="currentColor" /> : <Volume2 size={16} />}
            {playing ? t('tts.stop') : t('tts.listen')}
          </button>
          <button type="button" onClick={() => save({ rate: p.rate === 1 ? 0.75 : 1 })}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1.5 text-xs font-semibold ring-1 transition ${p.rate !== 1 ? 'bg-amber-50 text-amber-800 ring-amber-200' : 'bg-white text-slate-600 ring-slate-200 hover:bg-slate-50'}`}
            aria-pressed={p.rate !== 1} title={t('tts.slowHelp')}>
            <Gauge size={13} />{p.rate !== 1 ? t('tts.slow') : t('tts.normal')}
          </button>
          <div className="inline-flex overflow-hidden rounded-full text-xs font-semibold ring-1 ring-slate-200" role="group" aria-label={t('tts.accent')}>
            {[['en-GB', 'UK'], ['en-US', 'US']].map(([code, name]) => (
              <button key={code} type="button" onClick={() => save({ accent: code })} aria-pressed={p.accent === code}
                className={`px-2.5 py-1.5 transition ${p.accent === code ? 'bg-slate-800 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}>{name}</button>
            ))}
          </div>
        </div>
      )}
      <p className={`whitespace-pre-line leading-relaxed text-slate-800 ${compact ? 'text-sm' : ''} ${className}`} lang="en">
        {sentences.length ? sentences.map((s, i) => (
          <span key={i} className={`rounded transition-colors ${i === sentence ? 'bg-amber-200/70 text-slate-900' : ''}`}>{s}</span>
        )) : text}
      </p>
    </div>
  );
}
