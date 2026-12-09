import React from 'react';
import { CheckCircle2, AlertTriangle, XCircle, MinusCircle, ShieldCheck, ShieldAlert, BadgeCheck, Clock } from 'lucide-react';
import { useI18n } from '../../i18n';

export const DECISION_STYLE = {
  meets: ['bg-emerald-50 text-emerald-700 ring-emerald-200', CheckCircle2],
  borderline: ['bg-amber-50 text-amber-800 ring-amber-200', AlertTriangle],
  below: ['bg-red-50 text-red-700 ring-red-200', XCircle],
  incomplete: ['bg-slate-50 text-slate-600 ring-slate-200', MinusCircle],
  not_assessed: ['bg-slate-50 text-slate-500 ring-slate-200', MinusCircle],
  no_evidence: ['bg-slate-50 text-slate-500 ring-slate-200', MinusCircle],
};

/** Meets / borderline / below / not assessed: a category, never a score to rank by. */
export function DecisionBadge({ status, size = 'sm' }) {
  const { t } = useI18n();
  const [cls, Icon] = DECISION_STYLE[status] || DECISION_STYLE.no_evidence;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ring-1 ring-inset ${cls} ${size === 'lg' ? 'text-sm' : 'text-xs'}`}>
      <Icon size={size === 'lg' ? 15 : 13} />{t(`dec.${status}`)}
    </span>
  );
}

const fmt = (v) => (v === null || v === undefined ? '—' : Number(v) % 1 === 0 ? String(v) : Number(v).toFixed(2).replace(/0$/, ''));

/** Each scale the role needs: the estimate with its uncertainty interval against the cut point. */
export function DecisionRows({ decision, compact = false }) {
  const { t } = useI18n();
  if (!decision) return null;
  return (
    <div className="space-y-2">
      <div className={compact ? 'flex flex-wrap gap-1.5' : 'space-y-1.5'}>
        {decision.rows.map((r) => {
          const [cls, Icon] = DECISION_STYLE[r.status] || DECISION_STYLE.not_assessed;
          if (compact) {
            return (
              <span key={r.key} title={r.interval ? t('dec.interval', { lo: fmt(r.interval[0]), hi: fmt(r.interval[1]), cut: fmt(r.cut) }) : t('dec.not_assessed')}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] ring-1 ring-inset ${cls}`}>
                <Icon size={11} />{r.key === 'general' ? t('dec.general') : t(`wp.c.${r.key}`)} {r.required}
              </span>
            );
          }
          return (
            <div key={r.key} className={`flex flex-wrap items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm ring-1 ring-inset ${cls}`}>
              <span className="flex items-center gap-1.5 font-medium"><Icon size={14} />{r.key === 'general' ? t('dec.general') : t(`wp.c.${r.key}`)}
                <span className="font-normal opacity-75">· {t('dec.needs', { level: r.required })}</span></span>
              <span className="text-xs">
                {r.status === 'not_assessed' ? t('dec.not_assessed') : (
                  <>
                    <b>{r.level}</b> · {t('dec.interval', { lo: fmt(r.interval[0]), hi: fmt(r.interval[1]), cut: fmt(r.cut) })}
                    {r.verified_answers > 0 && <span className="ml-1.5 inline-flex items-center gap-0.5"><BadgeCheck size={12} />{t('dec.verified')}</span>}
                    {r.stale && <span className="ml-1.5 inline-flex items-center gap-0.5"><Clock size={12} />{t('dec.stale')}</span>}
                  </>
                )}
              </span>
            </div>
          );
        })}
      </div>
      {!compact && (
        <>
          <p className="text-xs text-slate-600">{t(`dec.next.${decision.overall}`)}</p>
          <p className="text-[11px] text-slate-400" title={decision.method}>
            {t('dec.evidence', { kind: t(decision.evidence?.kind === 'verified screening' ? 'dec.evVerified' : 'dec.evPractice'), n: decision.evidence?.sessions ?? 0 })} · {t('dec.method', { z: decision.z })}
          </p>
        </>
      )}
    </div>
  );
}

/** Who is asking: the recruiter's organisation and whether an administrator verified it (learner side). */
export function RecruiterLine({ recruiter }) {
  const { t } = useI18n();
  if (!recruiter) return null;
  return (
    <div className="text-xs">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="font-semibold text-slate-800">{recruiter.organisation || recruiter.name}</span>
        {recruiter.verified
          ? <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700 ring-1 ring-emerald-200"><ShieldCheck size={12} />{t('trust.verified')}</span>
          : <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 font-semibold text-amber-800 ring-1 ring-amber-200"><ShieldAlert size={12} />{t('trust.unverified')}</span>}
      </div>
      <div className="mt-0.5 text-slate-500">
        {recruiter.organisation && <>{recruiter.name} · </>}
        {recruiter.website && <a href={/^https?:/.test(recruiter.website) ? recruiter.website : `https://${recruiter.website}`} target="_blank" rel="noopener noreferrer nofollow" className="underline">{recruiter.website}</a>}
        {recruiter.domain_match && <> · {t('trust.domain')}</>}
        {recruiter.invitations_30d !== undefined && <> · {t('trust.activity', { n: recruiter.invitations_30d })}</>}
      </div>
    </div>
  );
}
