import React from 'react';
import { AudioLines, Volume2, Info, Lightbulb, Globe2 } from 'lucide-react';
import { useI18n } from '../../i18n';

const PARTS = ['intelligibility', 'clarity', 'pace', 'stress'];

function speak(word) {
  try {
    const synth = window.speechSynthesis;
    if (!synth) return;
    synth.cancel();
    const u = new SpeechSynthesisUtterance(word);
    u.lang = 'en-GB';
    u.rate = 0.8;
    synth.speak(u);
  } catch { /* speech is optional */ }
}

/** The pronunciation estimate of one answer: how easy it was to understand, its parts, words to practise (with a
 *  "hear it" button) and the Sri Lankan English sounds that were not counted against the learner. */
export default function PronunciationCard({ data, compact = false }) {
  const { t } = useI18n();
  if (!data || data.score == null) return null;
  const canSpeak = typeof window !== 'undefined' && 'speechSynthesis' in window;
  return (
    <section className="rounded-xl border border-slate-200 p-4 sm:p-5" aria-labelledby="pron-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-violet-50 text-violet-600"><AudioLines size={22} /></span>
          <div>
            <h3 id="pron-title" className="text-lg font-bold text-slate-900">{t('ux.pr.title')}</h3>
            <p className="text-sm text-slate-500">{t(`ux.pr.label.${data.label}`)}</p>
          </div>
        </div>
        <div className="text-right">
          <div className="text-3xl font-bold text-slate-900">{data.score}</div>
          <span className="badge-amber">{t(data.in_overall ? 'ux.pr.counted' : 'ux.pr.indicative')}</span>
        </div>
      </div>

      <div className={`mt-4 grid gap-3 ${compact ? 'sm:grid-cols-2' : 'sm:grid-cols-4'}`}>
        {PARTS.filter((k) => data.components?.[k] != null).map((k) => (
          <div key={k}>
            <div className="flex justify-between text-sm"><span className="font-medium text-slate-700">{t(`ux.pr.${k}`)}</span><span className="text-slate-500">{Math.round(data.components[k] * 100)}%</span></div>
            <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-violet-500" style={{ width: `${Math.round(data.components[k] * 100)}%` }} />
            </div>
          </div>
        ))}
      </div>

      {data.unclear_words?.length > 0 && (
        <div className="mt-4">
          <div className="text-sm font-semibold text-slate-800">{t('ux.pr.practise')}</div>
          <div className="mt-2 flex flex-wrap gap-2" lang="en">
            {data.unclear_words.map((w) => (
              <button key={w} type="button" disabled={!canSpeak} onClick={() => speak(w)} title={canSpeak ? t('ux.pr.hear') : undefined}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-[15px] font-medium text-slate-800 transition hover:border-violet-300 hover:bg-violet-50 disabled:cursor-default">
                {canSpeak && <Volume2 size={14} className="text-violet-600" />}{w}
              </button>
            ))}
          </div>
        </div>
      )}

      {data.advice?.length > 0 && (
        <ul className="mt-4 space-y-1.5">
          {data.advice.map((a, i) => <li key={i} className="flex gap-2 text-[15px] text-slate-700" lang="en"><Lightbulb size={16} className="mt-0.5 shrink-0 text-amber-500" />{a}</li>)}
        </ul>
      )}

      <div className="mt-4 flex gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">
        <Globe2 size={17} className="mt-0.5 shrink-0" />
        <div>
          <p>{t('ux.pr.accent')}</p>
          {data.accent_tolerated?.length > 0 && (
            <p className="mt-1 font-medium">{t('ux.pr.tolerated', { list: data.accent_tolerated.map((a) => a.feature).join(', ') })}</p>
          )}
        </div>
      </div>
      <p className="mt-3 flex gap-1.5 text-xs text-slate-500"><Info size={13} className="mt-0.5 shrink-0" />{t(data.in_overall ? 'ux.pr.noteCounted' : 'ux.pr.note')}</p>
    </section>
  );
}
