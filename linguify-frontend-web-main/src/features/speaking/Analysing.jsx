import React, { useEffect, useMemo, useState } from 'react';
import { AudioLines, ShieldCheck, Gauge, Scale, SpellCheck2, Sparkles, Check, Flame, Zap, Lightbulb } from 'lucide-react';

// What really happens to the answer, in order (assessment service: Whisper, validation, rule metrics, three scoring
// runs, coaching checks). The times are typical, so the bar moves honestly and waits on the last step if needed.
const STEPS = [
  { icon: AudioLines, label: 'Turning your speech into text', secs: 6 },
  { icon: ShieldCheck, label: 'Checking it is English and on topic', secs: 4 },
  { icon: Gauge, label: 'Measuring fluency: speed, pauses, fillers', secs: 3 },
  { icon: Scale, label: 'Three independent scoring runs', secs: 12 },
  { icon: SpellCheck2, label: 'Verifying every correction against your words', secs: 7 },
  { icon: Sparkles, label: 'Writing your model answer and vocabulary', secs: 8 },
];
const TOTAL = STEPS.reduce((n, s) => n + s.secs, 0);

// A light quick-fire round while the answer is scored: which is the more natural spoken English? Items are graded
// by CEFR level (common learner errors at each level), so every learner gets questions they can manage.
const QUIZ = {
  A: [
    ['I ___ to school every day.', ['go', 'goes', 'going', 'gone'], 0, '"I" takes the base form: I go.'],
    ['She ___ two brothers.', ['have', 'has', 'having', 'is have'], 1, 'He / she / it has.'],
    ['Yesterday I ___ a film.', ['watch', 'watching', 'watched', 'am watch'], 2, 'Past time, past simple: watched.'],
    ['I am good ___ football.', ['in', 'at', 'on', 'for'], 1, 'Good at + an activity.'],
    ['Can you ___ me the time?', ['say', 'tell', 'speak', 'talk'], 1, 'Tell someone something.'],
    ['There ___ many people in Colombo.', ['is', 'are', 'be', 'am'], 1, 'Many people: plural, are.'],
  ],
  B: [
    ['I have lived here ___ 2019.', ['for', 'since', 'from', 'at'], 1, 'Since + a point in time.'],
    ['If I ___ more time, I would travel.', ['have', 'had', 'will have', 'am having'], 1, 'Second conditional: if + past.'],
    ['I look forward to ___ from you.', ['hear', 'hearing', 'heard', 'be heard'], 1, 'Look forward to + -ing.'],
    ['She suggested ___ early.', ['to leave', 'leaving', 'leave', 'left'], 1, 'Suggest + -ing.'],
    ['It was ___ interesting talk.', ['a', 'an', 'the', '—'], 1, '"an" before a vowel sound.'],
    ['I\'m used to ___ in English at work.', ['speak', 'speaking', 'spoke', 'speaks'], 1, 'Be used to + -ing.'],
  ],
  C: [
    ['Had I known, I ___ differently.', ['would act', 'would have acted', 'acted', 'will act'], 1, 'Inverted third conditional.'],
    ['The proposal was ___ by the board.', ['turned down', 'turned off', 'turned up', 'turned over'], 0, 'Turn down = reject.'],
    ['Not only ___ late, but he also forgot.', ['he was', 'was he', 'he is', 'did he was'], 1, 'Inversion after "not only".'],
    ['We need to ___ the risks against the benefits.', ['weigh', 'weight', 'measure up', 'balance on'], 0, 'Weigh X against Y.'],
    ['Her argument is ___ convincing.', ['highly', 'tall', 'heavily', 'strongly very'], 0, 'Collocation: highly convincing.'],
    ['It\'s high time we ___ a decision.', ['make', 'made', 'will make', 'making'], 1, 'It\'s high time + past form.'],
  ],
};
const TIPS = [
  'Examiners reward answers that give a reason and an example, not just yes or no.',
  'A short pause to think is fine; long silences and many "um"s lower fluency.',
  'Linking words (however, for example, as a result) make an answer easier to follow.',
  'Your pronunciation estimate is shown separately; it never lowers the main score by itself.',
  'Every correction you see is checked against the words you actually said.',
  'Speaking at about 110-150 words a minute sounds natural in an interview.',
];
const TILES = [
  ['bg-red-500 hover:bg-red-600', '▲'], ['bg-blue-500 hover:bg-blue-600', '◆'],
  ['bg-amber-500 hover:bg-amber-600', '●'], ['bg-emerald-500 hover:bg-emerald-600', '■'],
];

function band(level) {
  return /^C/.test(level || '') ? 'C' : /^B/.test(level || '') ? 'B' : 'A';
}

function Quiz({ level }) {
  const items = useMemo(() => [...QUIZ[band(level)]].sort(() => Math.random() - 0.5), [level]);
  const [i, setI] = useState(0);
  const [picked, setPicked] = useState(null);
  const [score, setScore] = useState(0);
  const [streak, setStreak] = useState(0);
  const [time, setTime] = useState(15);
  const q = items[i % items.length];
  useEffect(() => {
    if (picked !== null) return undefined;
    if (time <= 0) { setPicked(-1); setStreak(0); return undefined; }
    const id = setTimeout(() => setTime((x) => x - 1), 1000);
    return () => clearTimeout(id);
  }, [time, picked]);
  const choose = (k) => {
    if (picked !== null) return;
    setPicked(k);
    if (k === q[2]) { setScore((s) => s + 100 + time * 10 + streak * 20); setStreak((s) => s + 1); } else setStreak(0);
  };
  const next = () => { setI((x) => x + 1); setPicked(null); setTime(15); };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 text-left sm:p-5">
      <div className="flex items-center justify-between gap-2 text-xs font-semibold">
        <span className="badge-brand"><Zap size={12} />Quick-fire · CEFR {band(level)}-level</span>
        <span className="flex items-center gap-3 text-slate-500">
          {streak > 1 && <span className="flex items-center gap-1 text-orange-600"><Flame size={14} />{streak}</span>}
          <span className="font-mono">{score} pts</span>
          <span className={`grid h-7 w-7 place-items-center rounded-full font-mono ${time <= 5 && picked === null ? 'bg-red-100 text-red-700' : 'bg-slate-100'}`}>{picked === null ? time : '·'}</span>
        </span>
      </div>
      <p className="mt-3 text-lg font-semibold text-slate-900" lang="en">{q[0]}</p>
      <div className="mt-3 grid grid-cols-2 gap-2">
        {q[1].map((opt, k) => {
          const right = picked !== null && k === q[2];
          const wrong = picked === k && k !== q[2];
          return (
            <button key={opt} type="button" onClick={() => choose(k)} disabled={picked !== null}
              className={`flex min-h-[3.25rem] items-center gap-2 rounded-xl px-3 py-2 text-left text-[15px] font-bold text-white shadow-sm transition active:scale-[.98] ${TILES[k][0]}
                ${picked !== null && !right && !wrong ? 'opacity-35' : ''} ${right ? 'ring-4 ring-emerald-200' : ''} ${wrong ? 'ring-4 ring-red-200' : ''}`}>
              <span className="text-lg leading-none opacity-80" aria-hidden="true">{TILES[k][1]}</span>
              <span lang="en">{opt}</span>
              {right && <Check size={18} className="ml-auto" />}
            </button>
          );
        })}
      </div>
      {picked !== null && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 animate-fade-up">
          <p className={`text-sm ${picked === q[2] ? 'text-emerald-700' : 'text-slate-600'}`}>
            <strong>{picked === q[2] ? 'Correct! ' : picked === -1 ? 'Time is up. ' : 'Not quite. '}</strong>{q[3]}
          </p>
          <button type="button" onClick={next} className="btn-secondary btn-sm">Next</button>
        </div>
      )}
    </div>
  );
}

/** The wait while an answer is scored: the real steps with an honest progress bar, a rotating tip, and an optional
 *  quick-fire question round (professional gamification: short, level-matched, no penalty, never part of the score). */
export default function Analysing({ level, part }) {
  const [elapsed, setElapsed] = useState(0);
  const [play, setPlay] = useState(false);
  useEffect(() => {
    const id = setInterval(() => setElapsed((e) => e + 0.5), 500);
    return () => clearInterval(id);
  }, []);
  let acc = 0;
  const current = STEPS.findIndex((s) => { acc += s.secs; return elapsed < acc; });
  const step = current === -1 ? STEPS.length - 1 : current;
  // eases towards 96% and waits there: the bar never claims the result is ready before it is
  const pct = Math.min(96, (elapsed / TOTAL) * 90 + (elapsed > TOTAL ? 6 * (1 - Math.exp(-(elapsed - TOTAL) / 20)) : 0));
  const tip = TIPS[Math.floor(elapsed / 7) % TIPS.length];

  return (
    <div className="card overflow-hidden" lang="en">
      <div className="relative bg-brand-deep px-6 py-8 text-center text-white sm:px-10">
        <div className="pointer-events-none absolute inset-0 opacity-30" aria-hidden="true">
          <div className="absolute -left-10 top-0 h-40 w-40 rounded-full bg-accent-400/40 blur-3xl" />
          <div className="absolute -right-10 bottom-0 h-40 w-40 rounded-full bg-brand-300/40 blur-3xl" />
        </div>
        <div className="relative mx-auto flex h-24 items-end justify-center gap-1.5" aria-hidden="true">
          {Array.from({ length: 13 }).map((_, i) => (
            <span key={i} className="w-2 origin-bottom rounded-full bg-white/80 animate-wave"
              style={{ height: `${30 + ((i * 37) % 60)}%`, animationDelay: `${(i % 6) * 0.12}s` }} />
          ))}
        </div>
        <h2 className="relative mt-5 text-2xl font-bold">Analysing your answer{part ? ` to Part ${part}` : ''}</h2>
        <p className="relative mt-1 text-sm text-brand-100">This usually takes 20 to 45 seconds. Please keep this page open.</p>
        <div className="relative mx-auto mt-5 h-2.5 max-w-md overflow-hidden rounded-full bg-white/15"
          role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)} aria-label="Analysis progress">
          <div className="h-full rounded-full bg-gradient-to-r from-accent-400 to-white transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
      </div>
      <div className="grid gap-6 p-6 sm:p-8 md:grid-cols-[1fr_1.1fr]">
        <ol className="space-y-2.5" aria-live="polite">
          {STEPS.map((s, i) => {
            const done = i < step;
            const now = i === step;
            const Icon = s.icon;
            return (
              <li key={s.label} className={`flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${now ? 'bg-brand-50 font-semibold text-brand-800' : done ? 'text-slate-500' : 'text-slate-400'}`}>
                <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${done ? 'bg-emerald-500 text-white' : now ? 'bg-brand-600 text-white animate-pulse' : 'bg-slate-100'}`}>
                  {done ? <Check size={15} /> : <Icon size={15} />}
                </span>
                {s.label}
              </li>
            );
          })}
        </ol>
        <div className="space-y-4">
          <p className="flex gap-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900 animate-fade-up" key={tip}><Lightbulb size={17} className="mt-0.5 shrink-0" />{tip}</p>
          {play ? <Quiz level={level} /> : (
            <div className="rounded-xl border border-dashed border-slate-300 p-5 text-center">
              <p className="font-semibold text-slate-800">While you wait</p>
              <p className="mt-1 text-sm text-slate-500">A quick-fire round of grammar questions at your level. Just for fun: it never affects your score.</p>
              <button type="button" onClick={() => setPlay(true)} className="btn-primary btn-sm mt-3"><Zap size={15} />Play quick-fire</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
