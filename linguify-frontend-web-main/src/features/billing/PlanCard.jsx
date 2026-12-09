import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Crown, Sparkles } from 'lucide-react';
import { fetchMyPlan } from '../../api/billing';
import { useI18n } from '../../i18n';
import { useAuth } from '../../context/AuthContext';
import { roleKind } from '../../utils/roles';

// Shows the current plan and what is left of this period's allowance
export default function PlanCard() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [ent, setEnt] = useState(null);
  useEffect(() => { fetchMyPlan().then((r) => setEnt(r.data)).catch(() => setEnt(null)); }, []);
  if (!ent) return null;

  const [kind] = Object.keys(ent.limits);
  const limit = ent.limits[kind];
  const used = ent.used[kind] || 0;
  const free = ent.plan_code === 'free' || ent.plan_code === 'recruiter_free';
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 0;

  if (roleKind(user?.role) === 'teacher' && ent.plan_code === 'free') {
    return (
      <div className="card flex flex-col sm:flex-row sm:items-center justify-between gap-4 px-5 py-4">
        <div className="flex items-center gap-4">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-500"><Crown size={22} /></span>
          <div>
            <div className="font-bold text-slate-900">{t('plan.noLicence')}</div>
            <div className="text-sm text-slate-500">{t('plan.noLicenceText')}</div>
          </div>
        </div>
        <Link to="/pricing" className="btn-secondary btn-sm !px-4 !py-2">{t('speak.seePlans')}</Link>
      </div>
    );
  }

  return (
    <div className="card flex flex-col justify-between gap-4 px-5 py-4 sm:flex-row sm:items-center">
      <div className="flex min-w-0 items-center gap-4">
        <span className="icon-tile h-10 w-10 bg-slate-50 text-slate-500 ring-slate-200"><Crown size={19} /></span>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
            {ent.plan_name}{ent.source === 'institution' && <span className="font-normal text-slate-500">· {t('plan.throughSchool')}</span>}
            {ent.pilot && <span className="badge-green">{t('site.pilotBadge')}</span>}
          </div>
          <div className="text-sm text-slate-500">
            {ent.pilot
              ? t('site.pilotUsage', { used, kind: t(`plan.${kind}`) })
              : <>{limit === null ? t('plan.unlimited') : t('plan.used', { used, limit })} {t(`plan.${kind}`)}</>}
            {ent.renews_or_ends && ` · ${t('plan.until', { date: new Date(ent.renews_or_ends).toLocaleDateString() })}`}
          </div>
          {limit !== null && !ent.pilot && (
            <div className="mt-2 h-1.5 w-48 max-w-full rounded-full bg-slate-100">
              <div className={`h-1.5 rounded-full ${pct >= 100 ? 'bg-red-500' : 'bg-brand-600'}`} style={{ width: `${pct}%` }} />
            </div>
          )}
        </div>
      </div>
      {free && <Link to="/pricing" className="btn btn-sm shrink-0 bg-amber-400 !px-4 !py-2 text-slate-900 hover:bg-amber-300"><Sparkles size={15} />{t('plan.upgrade')}</Link>}
    </div>
  );
}
