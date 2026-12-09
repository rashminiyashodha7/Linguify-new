import React from 'react';
import { CheckCircle2, AlertTriangle, Target, BookMarked, Sparkles, MessageSquareQuote, HelpCircle, ShieldCheck } from 'lucide-react';
import { useI18n } from '../../i18n';
import { SpeakableText, SpeakButton } from '../../components/Speak';

const RUBRIC = ['coverage', 'length', 'level_fit', 'spoken_style', 'safety'];

/** "Quality checked": the model answer passed the rubric (model_answer_check.py) before it was shown. */
function QualityBadge({ check }) {
  const { t } = useI18n();
  if (!check?.passed) return null;
  const detail = RUBRIC.map((k) => `${t(`tts.c.${k}`)} ${Math.round((check.criteria?.[k] ?? 0) * 100)}%`).join(' · ');
  return (
    <span className="badge-green cursor-help" title={`${t('tts.qualityHelp')}\n${detail}`}>
      <ShieldCheck size={13} />{t('tts.qualityChecked')}
    </span>
  );
}

const STATUS = {
  good: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  developing: 'bg-amber-50 text-amber-800 ring-amber-200',
  focus: 'bg-red-50 text-red-700 ring-red-200',
  not_measured: 'bg-slate-100 text-slate-500 ring-slate-200',
};

function evidenceText(t, d) {
  const e = d.evidence || {};
  switch (d.name) {
    case 'confidence':
      return t('coach.ev.confidence', { wpm: e.speech_rate_wpm ?? '—', ppm: e.pauses_per_minute ?? '—', fpm: e.fillers_per_minute ?? '—' });
    case 'relevance':
      return e.on_topic ? (e.questions_not_addressed ? t('coach.ev.relevancePartly', { n: e.questions_not_addressed }) : t('coach.ev.relevanceOk')) : t('coach.ev.offTopic');
    case 'accuracy':
      return t('coach.ev.accuracy', { n: e.errors, per100: e.errors_per_100_words ?? '—' });
    case 'meaning':
      return t('coach.ev.meaning', { n: e.errors_that_change_meaning });
    case 'situational_usage':
      return t('coach.ev.situation', { n: e.register_or_appropriacy_errors });
    default:
      return '';
  }
}

/** The transcript with each verified error in red, struck through, followed by its correction in green.
 *  Words the speech recogniser was unsure of are underlined in grey: they may not be what the learner said. */
export function MarkedTranscript({ coaching, transcript }) {
  const { t } = useI18n();
  const segs = coaching?.segments?.length ? coaching.segments : [{ text: transcript || '', kind: 'plain' }];
  return (
    <p className="rounded-xl bg-white p-4 leading-8 text-slate-800 ring-1 ring-slate-200" lang="en">
      {segs.map((s, i) => {
        if (s.kind === 'error') {
          const c = coaching.corrections[s.correction] || {};
          return (
            <span key={i} title={c.explanation}>
              <span className={`rounded px-0.5 line-through decoration-2 ${c.asr_uncertain ? 'bg-slate-100 text-slate-500 decoration-slate-400' : 'bg-red-50 text-red-700 decoration-red-400'}`}>{s.text}</span>
              <sup className="mx-0.5 text-[10px] font-bold text-slate-400">{s.correction + 1}</sup>
              <span className="rounded bg-emerald-50 px-1 font-semibold text-emerald-700">{c.corrected}</span>
            </span>
          );
        }
        if (s.kind === 'unclear') {
          return <span key={i} className="underline decoration-dotted decoration-slate-400 underline-offset-4" title={t('coach.unclearWord')}>{s.text}</span>;
        }
        return <span key={i}>{s.text}</span>;
      })}
    </p>
  );
}

export function DeliveryProfile({ delivery }) {
  const { t } = useI18n();
  if (!delivery?.length) return null;
  return (
    <div>
      <h3 className="flex items-center gap-2 font-bold text-slate-900"><Target size={18} className="text-brand-600" />{t('coach.delivery')}</h3>
      <p className="mt-1 text-xs text-slate-500">{t('coach.deliveryNote')}</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-5">
        {delivery.map((d) => (
          <div key={d.name} className={`rounded-xl p-3 ring-1 ring-inset ${STATUS[d.status] || STATUS.not_measured}`}>
            <div className="text-xs font-semibold uppercase tracking-wide">{t(`coach.dim.${d.name}`)}</div>
            <div className="mt-1 text-sm font-bold">{t(`coach.status.${d.status}`)}</div>
            <div className="mt-1 text-[11px] leading-snug opacity-80">{evidenceText(t, d)}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function CoachingPanel({ coaching, transcript, compact = false }) {
  const { t } = useI18n();
  if (!coaching) {
    return transcript ? (
      <div>
        <h3 className="font-bold text-slate-900">{t('coach.whatWeHeard')}</h3>
        <p className="mt-2 rounded-xl bg-white p-4 text-slate-700 ring-1 ring-slate-200" lang="en">{transcript}</p>
      </div>
    ) : null;
  }
  const corrections = coaching.corrections || [];
  const misheard = corrections.filter((c) => c.asr_uncertain).length;
  return (
    <div className="space-y-6">
      <DeliveryProfile delivery={coaching.delivery} />

      <div>
        <h3 className="flex items-center gap-2 font-bold text-slate-900"><MessageSquareQuote size={18} className="text-brand-600" />{t('coach.yourAnswer')}</h3>
        <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
          <span><span className="rounded bg-red-50 px-1 text-red-700 line-through">{t('coach.legendError')}</span> → <span className="rounded bg-emerald-50 px-1 font-semibold text-emerald-700">{t('coach.legendFix')}</span></span>
          <span className="underline decoration-dotted underline-offset-4">{t('coach.legendUnclear')}</span>
        </p>
        <div className="mt-3"><MarkedTranscript coaching={coaching} transcript={transcript} /></div>
      </div>

      {corrections.length > 0 ? (
        <div>
          <h3 className="font-bold text-slate-900">{t('coach.corrections', { n: corrections.length })}</h3>
          <ol className="mt-3 space-y-2">
            {corrections.map((c, i) => (
              <li key={i} className="rounded-xl border border-slate-200 bg-white p-3 text-sm">
                <div className="flex flex-wrap items-center gap-2" lang="en">
                  <span className="grid h-5 w-5 place-items-center rounded-full bg-slate-100 text-[11px] font-bold text-slate-500">{i + 1}</span>
                  <span className={`rounded px-1.5 py-0.5 line-through ${c.asr_uncertain ? 'bg-slate-100 text-slate-500' : 'bg-red-50 text-red-700'}`}>{c.original}</span>
                  <span className="text-slate-400">→</span>
                  <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700">{c.corrected}</span>
                  <SpeakButton text={c.corrected} />
                  <span className="badge-gray">{t(`coach.type.${c.type}`)}</span>
                  {c.meaning_impact && <span className="badge-amber">{t('coach.changesMeaning')}</span>}
                </div>
                {c.explanation && <p className="mt-1.5 text-slate-600" lang="en">{c.explanation}</p>}
                {c.asr_uncertain && (
                  <p className="mt-1.5 flex gap-1.5 text-xs text-slate-500"><HelpCircle size={14} className="shrink-0" />{t('coach.maybeMisheard', { words: (c.unsure_words || []).join(', ') })}</p>
                )}
              </li>
            ))}
          </ol>
          {misheard > 0 && <p className="mt-2 text-xs text-slate-500">{t('coach.misheardNote')}</p>}
        </div>
      ) : (
        <p className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700"><CheckCircle2 size={16} />{t('coach.noErrors')}</p>
      )}

      {coaching.unanswered?.length > 0 && (
        <div className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          <div><div className="font-semibold">{t('coach.unanswered')}</div><ul className="mt-1 list-disc ml-4" lang="en">{coaching.unanswered.map((u, i) => <li key={i}>{u}</li>)}</ul></div>
        </div>
      )}

      {coaching.model_answer ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
          <h3 className="flex flex-wrap items-center gap-2 font-bold text-slate-900">
            <Sparkles size={18} className="text-brand-600" />{t('coach.modelAnswer')}
            {coaching.model_answer_level && <span className="badge-brand">CEFR {coaching.model_answer_level}</span>}
            <QualityBadge check={coaching.model_answer_check} />
          </h3>
          <p className="mt-1 text-xs text-slate-500">{t('coach.modelAnswerNote')}</p>
          <div className="mt-3"><SpeakableText text={coaching.model_answer} compact={compact} /></div>
        </div>
      ) : coaching.model_answer_check?.withheld ? (
        <p className="flex gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
          <ShieldCheck size={16} className="mt-0.5 shrink-0 text-slate-400" />{t('tts.withheld')}
        </p>
      ) : null}

      {coaching.vocabulary?.length > 0 && (
        <div>
          <h3 className="flex items-center gap-2 font-bold text-slate-900"><BookMarked size={18} className="text-violet-600" />{t('coach.vocabulary')}</h3>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {coaching.vocabulary.map((v, i) => (
              <div key={i} className="rounded-xl border border-slate-200 bg-white p-4 text-sm" lang="en">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1"><span className="text-base font-bold text-violet-700">{v.item}</span><SpeakButton text={v.item} /></span>
                  {v.used_by_learner && <span className="badge-green">{t('coach.youUsedIt')}</span>}
                </div>
                <p className="mt-1 text-slate-600">{v.meaning}</p>
                <p className="mt-2 flex items-start gap-1 rounded-lg bg-slate-50 p-2 text-slate-700"><span className="flex-1">“{v.example}”</span><SpeakButton text={v.example} /></p>
                {v.situation && <p className="mt-2 text-xs text-slate-500"><span className="font-semibold">{t('coach.whenToUse')}:</span> {v.situation}</p>}
              </div>
            ))}
          </div>
        </div>
      )}

      {coaching.verification && (
        <p className="text-[11px] text-slate-400">
          {t('coach.checked', { kept: coaching.verification.corrections_kept, proposed: coaching.verification.corrections_proposed })} · {coaching.version}
        </p>
      )}
    </div>
  );
}
