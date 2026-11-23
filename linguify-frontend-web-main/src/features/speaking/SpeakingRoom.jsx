import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Mic, Square, Loader2, CheckCircle2, BookOpen, AlertCircle, ArrowRight, Clock, Sparkles, X, Info } from 'lucide-react';
import { fetchTask } from '../../api/session';
import { uploadAudio } from '../../api/assessment';
import { useRecorder } from '../../hooks/useRecorder';
import { useI18n } from '../../i18n';
import { Logo, LanguageSwitcher } from '../../components/Brand';

// FR4: guideline card shown before the assessment, from the instructions in the question banks
const GUIDELINES = [['speak.p1', 'speak.p1Time', ['speak.p1Tip1', 'speak.p1Tip2']],
                    ['speak.p2', 'speak.p2Time', ['speak.p2Tip1', 'speak.p2Tip2']],
                    ['speak.p3', 'speak.p3Time', ['speak.p3Tip1', 'speak.p3Tip2']]];
const CRITERIA = ['fluency_coherence', 'lexical_resource', 'grammar'];

function Stepper({ current, done }) {
  return (
    <ol className="flex items-center gap-2" aria-label="Progress">
      {[1, 2, 3].map((n) => (
        <li key={n} className="flex items-center gap-2">
          <span className={`grid h-8 w-8 place-items-center rounded-full text-sm font-bold ${
            n < current || (n === current && done) ? 'bg-emerald-500 text-white'
              : n === current ? 'bg-brand-600 text-white ring-4 ring-brand-100' : 'bg-slate-200 text-slate-500'}`}>
            {n < current || (n === current && done) ? <CheckCircle2 size={16} /> : n}
          </span>
          {n < 3 && <span className={`h-0.5 w-8 sm:w-14 rounded ${n < current ? 'bg-emerald-400' : 'bg-slate-200'}`} />}
        </li>
      ))}
    </ol>
  );
}

function TimerRing({ seconds, total, recording }) {
  const pct = total ? Math.max(0, Math.min(1, seconds / total)) : 0;
  return (
    <div className="relative h-24 w-24">
      <svg viewBox="0 0 36 36" className="h-24 w-24 -rotate-90">
        <circle cx="18" cy="18" r="16" fill="none" stroke="#e2e8f0" strokeWidth="3" />
        <circle cx="18" cy="18" r="16" fill="none" stroke={recording ? '#ef4444' : '#4f46e5'} strokeWidth="3"
          strokeLinecap="round" strokeDasharray={`${pct * 100.5} 100.5`} className="transition-all duration-1000" />
      </svg>
      <div className="absolute inset-0 grid place-items-center font-mono text-xl font-bold text-slate-900">
        {Math.floor(seconds / 60)}:{(seconds % 60).toString().padStart(2, '0')}
      </div>
    </div>
  );
}

export default function SpeakingRoom() {
  const { t } = useI18n();
  const [status, setStatus] = useState('guide'); // guide | idle | loading | preparing | recording | analyzing | finished | terminated | limit
  const [task, setTask] = useState(null);
  const [timer, setTimer] = useState(0);
  const [phaseTotal, setPhaseTotal] = useState(0);
  const { audioBlob, startRecording, stopRecording } = useRecorder();
  const navigate = useNavigate();
  const [results, setResults] = useState(null);
  const [currentPart, setCurrentPart] = useState(1);
  const [sessionId, setSessionId] = useState(null);
  const [part2Topic, setPart2Topic] = useState(null);
  const [validationError, setValidationError] = useState(null);

  const initSession = async () => {
    setStatus('loading');
    try {
      // Fix (D18): uses the shared API module instead of a hard-coded service address
      const res = await fetchTask(`part_${currentPart}`, sessionId, currentPart === 3 ? part2Topic : null);
      const taskData = res.data.task;
      setSessionId(res.data.session_id);
      setTask(taskData);
      if (currentPart === 2) setPart2Topic(taskData.topic || taskData.cue_card);
      setTimer(taskData.prep_time || 15);
      setPhaseTotal(taskData.prep_time || 15);
      setStatus('preparing');
    } catch (err) {
      console.error('Start Session Error:', err);
      if (err.response?.status === 402) {
        // The plan's monthly assessments are used up
        setValidationError(err.response.data.error);
        setStatus('limit');
        return;
      }
      if (err.response?.status === 409) {
        // the assessment expired or was completed; the next start begins a new one
        setSessionId(null);
        setCurrentPart(1);
        setValidationError(err.response.data.error);
        setStatus('terminated');
        return;
      }
      setValidationError(t('speak.couldNotStart'));
      setStatus('terminated');
    }
  };

  useEffect(() => {
    let interval;
    if (timer > 0 && (status === 'preparing' || status === 'recording')) {
      interval = setInterval(() => setTimer((prev) => prev - 1), 1000);
    } else if (timer === 0 && status === 'preparing') {
      handleStartRecording();
    } else if (timer === 0 && status === 'recording') {
      handleStopRecording();
    }
    return () => clearInterval(interval);
  }, [timer, status]);

  const handleStartRecording = async () => {
    try {
      await startRecording();
    } catch (e) {
      setValidationError(t('speak.micNeeded'));
      setStatus('terminated');
      return;
    }
    setTimer(task?.speaking_time || 120);
    setPhaseTotal(task?.speaking_time || 120);
    setStatus('recording');
  };

  const handleStopRecording = () => {
    stopRecording();
    setStatus('analyzing');
  };

  useEffect(() => {
    if (currentPart > 1) initSession();
  }, [currentPart]);

  useEffect(() => {
    // audioBlob is cleared when a recording starts, so only this part's new recording is sent
    if (audioBlob && status === 'analyzing') {
      const submitData = async () => {
        const ext = audioBlob.type.includes('mp4') ? 'mp4' : audioBlob.type.includes('ogg') ? 'ogg' : 'webm';
        const formData = new FormData();
        formData.append('audio', audioBlob, `recording.${ext}`);
        formData.append('session_id', sessionId);
        formData.append('part', `part_${currentPart}`);
        try {
          const res = await uploadAudio(formData);
          setResults(res.data.analysis);
          setStatus('finished');
        } catch (err) {
          console.error('Analysis Error:', err);
          if (err.response?.status === 422) {
            // The validation agent found no English answer to assess
            setValidationError(err.response.data.error);
            setStatus('terminated');
          } else if (err.response && [404, 409].includes(err.response.status)) {
            setValidationError(err.response.data.error || t('speak.notOpen'));
            setSessionId(null);
            setCurrentPart(1);
            setStatus('terminated');
          } else if (err.code === 'ECONNABORTED') {
            setValidationError(t('speak.slow'));
            setStatus('terminated');
          } else {
            setValidationError(t('speak.couldNotAnalyse'));
            setStatus('terminated');
          }
        }
      };
      submitData();
    }
  }, [audioBlob, status]);

  const notScored = results && results.scored === false;
  const retry = () => { setTask(null); setResults(null); setValidationError(null); setStatus('idle'); };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Focused exam header: no navigation that could interrupt a recording */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center gap-4 px-4 sm:px-6">
          <Logo to="/dashboard" />
          <div className="mx-auto hidden sm:block"><Stepper current={currentPart} done={status === 'finished'} /></div>
          <div className="ml-auto sm:ml-0 flex items-center gap-1">
            <LanguageSwitcher compact />
            {status !== 'recording' && (
              <button onClick={() => navigate('/dashboard')} className="btn-ghost !px-3" title={t('speak.exit')}><X size={18} /></button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 px-4 py-8 sm:py-12">
        <div className="mx-auto max-w-3xl">
          <div className="sm:hidden mb-6 flex justify-center"><Stepper current={currentPart} done={status === 'finished'} /></div>

          {status === 'guide' && (
            <div className="card p-6 sm:p-10">
              <div className="flex items-center gap-3">
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-brand-50 text-brand-600"><BookOpen size={22} /></span>
                <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900">{t('speak.beforeStart')}</h1>
              </div>
              <p className="mt-4 text-slate-600 leading-relaxed">{t('speak.intro')}</p>
              <div className="mt-6 space-y-3">
                {GUIDELINES.map(([title, time, tips], i) => (
                  <div key={title} className="rounded-2xl border border-slate-200 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="flex items-center gap-2 font-bold text-slate-900">
                        <span className="grid h-6 w-6 place-items-center rounded-full bg-brand-600 text-xs text-white">{i + 1}</span>{t(title)}
                      </span>
                      <span className="flex items-center gap-1 text-sm text-slate-500"><Clock size={14} />{t(time)}</span>
                    </div>
                    <ul className="mt-3 ml-8 list-disc space-y-1 text-sm text-slate-600">
                      {tips.map((tip) => <li key={tip}>{t(tip)}</li>)}
                    </ul>
                  </div>
                ))}
              </div>
              <p className="mt-5 flex gap-2 text-xs text-slate-500"><Info size={14} className="shrink-0 mt-0.5" />{t('common.estimateNote')}</p>
              <button onClick={() => setStatus('idle')} className="btn-primary btn-lg mt-6 w-full">{t('speak.understand')}<ArrowRight size={18} /></button>
            </div>
          )}

          {status === 'idle' && (
            <div className="card p-10 sm:p-14 text-center">
              <div className="mx-auto grid h-20 w-20 place-items-center rounded-3xl bg-brand-gradient text-white shadow-lift"><Mic size={38} /></div>
              <h1 className="mt-6 text-3xl font-extrabold text-slate-900">{t('speak.ready', { n: currentPart })}</h1>
              <p className="mt-3 text-slate-500">{t('speak.newTask')}</p>
              <button onClick={initSession} className="btn-primary btn-lg mt-8">{t('speak.startPart', { n: currentPart })}<ArrowRight size={18} /></button>
            </div>
          )}

          {status === 'loading' && (
            <div className="card p-14 text-center">
              <Loader2 className="mx-auto animate-spin text-brand-600" size={52} />
              <h2 className="mt-6 text-2xl font-bold text-slate-900">{t('speak.preparing', { n: currentPart })}</h2>
              <p className="mt-2 flex items-center justify-center gap-2 text-slate-500"><Sparkles size={16} />{t('speak.generating')}</p>
            </div>
          )}

          {(status === 'preparing' || status === 'recording') && task && (
            <div className="card overflow-hidden">
              <div className={`flex items-center justify-between gap-4 px-6 py-5 ${status === 'recording' ? 'bg-red-50' : 'bg-brand-50'}`}>
                <div>
                  <span className={status === 'recording' ? 'badge-red' : 'badge-brand'}>
                    {status === 'recording' && <span className="h-2 w-2 rounded-full bg-red-500 animate-pulse" />}
                    {t('speak.p' + currentPart).split('–')[0].trim()} · {status === 'recording' ? t('speak.recording') : t('speak.prepare')}
                  </span>
                  <p className="mt-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{t('speak.topic')}</p>
                  <p className="font-bold text-slate-900">{task.topic}</p>
                </div>
                <TimerRing seconds={timer} total={phaseTotal} recording={status === 'recording'} />
              </div>
              {/* the task itself stays in English: it is part of the English test */}
              <div className="p-6 sm:p-8" lang="en">
                {currentPart === 2 ? (
                  <div>
                    <p className="text-xl font-semibold leading-relaxed text-slate-900">{task.cue_card}</p>
                    <p className="mt-4 text-sm font-medium text-slate-500">{t('speak.youShould')}</p>
                    <ul className="mt-2 ml-6 list-disc space-y-1.5 text-lg text-slate-700">
                      {(task.bullets || []).map((b) => <li key={b}>{b}</li>)}
                    </ul>
                    {task.closing && <p className="mt-3 text-lg text-slate-700">{task.closing}</p>}
                  </div>
                ) : (
                  <ol className="space-y-4">
                    {(task.questions || []).map((q, i) => (
                      <li key={i} className="flex gap-3 text-lg leading-relaxed text-slate-800">
                        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-slate-100 text-sm font-bold text-brand-700">{i + 1}</span>{q}
                      </li>
                    ))}
                  </ol>
                )}
              </div>
              <div className="border-t border-slate-100 p-5 flex justify-center">
                {status === 'preparing' ? (
                  <button onClick={handleStartRecording} className="btn-primary btn-lg"><Mic size={20} />{t('speak.startSpeaking')}</button>
                ) : (
                  <button onClick={handleStopRecording} className="btn-danger btn-lg"><Square size={18} />{t('speak.stop')}</button>
                )}
              </div>
            </div>
          )}

          {status === 'analyzing' && (
            <div className="card p-14 text-center">
              <div className="relative mx-auto h-20 w-20">
                <span className="absolute inset-0 rounded-full bg-brand-200 animate-ping opacity-60" />
                <span className="relative grid h-20 w-20 place-items-center rounded-full bg-brand-600 text-white"><Sparkles size={34} /></span>
              </div>
              <h2 className="mt-8 text-2xl font-bold text-slate-900">{t('speak.analysing')}</h2>
              <p className="mt-2 text-slate-500">{t('speak.analysingText')}</p>
            </div>
          )}

          {status === 'limit' && (
            <div className="card p-12 text-center">
              <h2 className="text-2xl font-bold text-slate-900">{t('speak.limitTitle')}</h2>
              <p className="mt-2 text-slate-500">{validationError} {t('speak.limitText')}</p>
              <div className="mt-8 flex flex-wrap justify-center gap-3">
                <button onClick={() => navigate('/pricing')} className="btn-primary">{t('speak.seePlans')}</button>
                <button onClick={() => navigate('/dashboard')} className="btn-secondary">{t('speak.toDashboard')}</button>
              </div>
            </div>
          )}

          {status === 'terminated' && (
            <div className="card p-12 text-center">
              <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-amber-50 text-amber-500"><AlertCircle size={34} /></div>
              <h2 className="mt-5 text-2xl font-bold text-slate-900">{t('speak.notEvaluated')}</h2>
              <p className="mt-2 text-slate-600 max-w-md mx-auto">{validationError}</p>
              <div className="mt-8 flex flex-wrap justify-center gap-3">
                <button onClick={retry} className="btn-primary">{t('speak.tryAgain', { n: currentPart })}</button>
                <button onClick={() => navigate('/dashboard')} className="btn-secondary">{t('speak.toDashboard')}</button>
              </div>
            </div>
          )}

          {status === 'finished' && results && (
            <div className="card overflow-hidden">
              <div className="flex items-center gap-3 border-b border-slate-100 px-6 py-5">
                <CheckCircle2 className="text-emerald-500" size={28} />
                <h2 className="text-2xl font-bold text-slate-900">{t('speak.feedback', { n: currentPart })}</h2>
              </div>
              <div className="p-6 sm:p-8 space-y-5">
                {notScored ? <p className="text-amber-700">{results.feedback}</p> : (
                  <>
                    <div className="flex flex-wrap items-end justify-between gap-3">
                      <div>
                        <div className="text-5xl font-extrabold text-slate-900">{results.score}</div>
                        <div className="mt-1 text-sm text-slate-500">{results.score_label}</div>
                      </div>
                      {results.level && <span className="badge-brand !text-sm !px-3 !py-1">CEFR {results.level}</span>}
                    </div>
                    {results.needs_review && (
                      <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
                        <AlertCircle size={17} className="shrink-0" />{t('speak.sentToTeacher')}
                      </p>
                    )}
                    {results.criteria && (
                      <div className="grid sm:grid-cols-3 gap-3">
                        {CRITERIA.map((k) => (
                          <div key={k} className="rounded-xl bg-slate-50 p-4">
                            <div className="text-xs font-medium text-slate-500">{t(`crit.${k}`)}</div>
                            <div className="mt-1 text-2xl font-bold text-slate-900">{results.criteria[k]}</div>
                          </div>
                        ))}
                      </div>
                    )}
                    <blockquote className="rounded-xl border-l-4 border-brand-500 bg-brand-50/50 p-4 italic text-slate-700" lang="en">“{results.feedback}”</blockquote>
                    <div className="grid sm:grid-cols-2 gap-3 text-sm">
                      {results.weakness && <div className="rounded-xl border border-slate-200 p-4"><div className="font-semibold text-slate-900">{t('speak.focusOn')}</div><p className="mt-1 text-slate-600" lang="en">{results.weakness}</p></div>}
                      {results.next_step && <div className="rounded-xl border border-slate-200 p-4"><div className="font-semibold text-slate-900">{t('speak.nextStep')}</div><p className="mt-1 text-slate-600" lang="en">{results.next_step}</p></div>}
                    </div>
                    {/* How the score was reached: the measured evidence behind it */}
                    <details className="rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
                      <summary className="cursor-pointer font-semibold text-slate-800">{t('speak.howCalculated')}</summary>
                      <div className="mt-3 space-y-1.5">
                        {results.metrics && <p>{t('speak.measured', { words: results.metrics.word_count, wpm: results.metrics.speech_rate_wpm, pauses: results.metrics.silent_pauses, fillers: results.metrics.filled_pauses })}{results.metrics.mtld ? `, MTLD ${results.metrics.mtld}` : ''}.</p>}
                        {results.uncertainty?.runs > 1 && <p>{t('speak.scoredTimes', { n: results.uncertainty.runs, runs: results.uncertainty.run_scores.join(', ') })}</p>}
                        {results.quotes?.total > 0 && <p>{t('speak.quotesChecked', { v: results.quotes.verified, t: results.quotes.total })}</p>}
                        {results.intelligibility && <p>{t('speak.clarity', { label: results.intelligibility.label })}</p>}
                        <p>{t('common.estimateNote')}</p>
                      </div>
                    </details>
                  </>
                )}
              </div>
              <div className="border-t border-slate-100 p-5">
                {notScored ? (
                  <button onClick={retry} className="btn-primary w-full">{t('speak.tryAgain', { n: currentPart })}</button>
                ) : currentPart < 3 ? (
                  <button onClick={() => { setCurrentPart((p) => p + 1); setTask(null); setResults(null); setStatus('loading'); }}
                    className="btn-primary btn-lg w-full">{t('speak.proceed', { n: currentPart + 1 })}<ArrowRight size={18} /></button>
                ) : (
                  <button onClick={() => navigate('/dashboard')} className="btn-success btn-lg w-full">{t('speak.complete')}</button>
                )}
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
