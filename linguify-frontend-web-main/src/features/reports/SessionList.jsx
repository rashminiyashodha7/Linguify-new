import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { FileSearch, ChevronRight, Lock } from 'lucide-react';
import { useI18n } from '../../i18n';
import { CardTitle, fmtScore } from '../learner/LearnerInsights';

const PAGE = 15;

/** Every session of a track, newest first, grouped by day and numbered from Day 1. A session opens its full
 *  report when `hrefFor` gives a link and the report is available (answers of the last two years, shared). */
export default function SessionList({ block, hrefFor, title, note, right }) {
  const { t } = useI18n();
  const [shown, setShown] = useState(PAGE);
  const rows = (block?.history || []).slice().reverse();
  const pathway = block?.pathway;
  const visible = rows.slice(0, shown);
  const days = [];
  visible.forEach((r) => {
    const last = days[days.length - 1];
    if (last && last.date === r.date) last.items.push(r);
    else days.push({ date: r.date, day: r.day, items: [r] });
  });
  return (
    <div className="card card-pad">
      <CardTitle icon={FileSearch} color="text-cyan-600" right={right}>{title || t('dash.scoreRecords')}</CardTitle>
      <p className="-mt-2 mb-4 text-sm text-slate-500">{note || t('rep.listText', { n: rows.length })}</p>
      {rows.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">{t('dash.noAnswers')}</p> : (
        <div className="space-y-4">
          {days.map((d) => (
            <div key={d.date}>
              <div className="mb-1.5 flex items-center gap-2 text-xs font-semibold text-slate-400">
                <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-600">{t('rep.day', { n: d.day })}</span>{d.date}
              </div>
              <ul className="space-y-1.5">
                {d.items.map((r) => {
                  const href = r.detail_available && hrefFor ? hrefFor(r) : null;
                  const body = (
                    <>
                      <span className="min-w-0">
                        <span className="font-semibold text-slate-800">{t('rep.session', { n: r.n })}</span>
                        <span className="ml-2 inline-flex flex-wrap gap-1 align-middle">
                          <span className={r.complete ? 'badge-green' : 'badge-gray'}>{t('rep.parts', { n: r.parts_completed })}</span>
                          {r.screening && <span className="badge-brand">{t('rep.screening')}</span>}
                          {r.reviewed && <span className="badge-green">{t('dash.teacherReviewed')}</span>}
                          {r.pending_review > 0 && <span className="badge-amber">{t('dash.awaitingReview')}</span>}
                        </span>
                      </span>
                      <span className="flex shrink-0 items-center gap-2">
                        <span className="font-bold text-brand-700">{fmtScore(r.score, pathway)}</span>
                        <span className="rounded-md bg-brand-50 px-2 py-0.5 text-xs font-bold text-brand-700">{r.level}</span>
                        {href ? <ChevronRight size={16} className="text-slate-400" />
                          : <span title={r.detail_available ? t('rep.notShared') : t('rep.scoresOnly')}><Lock size={14} className="text-slate-300" /></span>}
                      </span>
                    </>
                  );
                  const cls = 'flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3 text-sm';
                  return (
                    <li key={r.session_id}>
                      {href ? <Link to={href} className={`${cls} transition hover:border-slate-300 hover:bg-slate-50`}>{body}</Link>
                        : <div className={`${cls} opacity-80`}>{body}</div>}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
          {rows.length > shown && (
            <button onClick={() => setShown((s) => s + PAGE)} className="btn-secondary w-full">
              {t('rep.showMore', { n: Math.min(PAGE, rows.length - shown) })}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
