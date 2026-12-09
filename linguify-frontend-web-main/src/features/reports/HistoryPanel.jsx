import React, { useEffect, useState } from 'react';
import { Info } from 'lucide-react';
import { useI18n } from '../../i18n';
import { ScoreHistoryChart, CriterionChart } from './ProgressCharts';
import SessionList from './SessionList';
import { PdfButton } from './download';

export function TrackTabs({ tracks, value, onChange }) {
  const { t } = useI18n();
  const keys = Object.keys(tracks || {});
  if (keys.length < 2) return null;
  return (
    <div className="inline-flex rounded-xl bg-slate-100 p-1" role="tablist">
      {['general', 'workplace'].filter((k) => tracks[k]).map((k) => (
        <button key={k} role="tab" aria-selected={value === k} onClick={() => onChange(k)}
          className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${value === k ? 'bg-white text-brand-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
          {t(k === 'workplace' ? 'rep.trackWorkplace' : 'rep.trackGeneral')}
          <span className="ml-1.5 text-xs font-medium text-slate-400">{tracks[k].sessions}</span>
        </button>
      ))}
    </div>
  );
}

/** A learner's score history as a recruiter or the holder of the profile link sees it: charts over every session,
 *  every session's scores, the full session reports when the learner shares them, and the PDF report. */
export default function HistoryPanel({ load, fullPdf, hrefFor, filename = 'linguify-progress.pdf' }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [track, setTrack] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    load().then((r) => { setData(r.data); setTrack(r.data.default_track); })
      .catch((e) => setError(e.response?.data?.error || t('rep.historyUnavailable')));
  }, []);

  if (error) return <div className="card card-pad text-sm text-slate-500">{error}</div>;
  if (!data) return <div className="card h-48 animate-pulse bg-slate-100" />;
  const block = data.tracks?.[track];
  if (!block) return <div className="card card-pad text-sm text-slate-500">{t('pub.notAssessed')}</div>;
  const years = Math.round((data.report_window_days || 730) / 365);
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">{t('rep.history')}</h2>
          <p className="text-sm text-slate-500">{t('rep.historyText', { first: block.first_date, n: block.sessions })}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <TrackTabs tracks={data.tracks} value={track} onChange={setTrack} />
          <PdfButton make={() => fullPdf(track)} filename={filename} label={t('rep.downloadFull')} />
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <ScoreHistoryChart block={block} />
        <CriterionChart block={block} />
      </div>
      {!data.sessions_shared && (
        <p className="flex gap-2 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600"><Info size={16} className="mt-0.5 shrink-0" />{t('rep.sharedNone')}</p>
      )}
      <SessionList block={block} hrefFor={data.sessions_shared ? hrefFor : null}
        note={t(data.sessions_shared ? 'rep.listShared' : 'rep.listScores', { n: block.sessions, years, max: data.pdf_max_sessions })} />
    </div>
  );
}
