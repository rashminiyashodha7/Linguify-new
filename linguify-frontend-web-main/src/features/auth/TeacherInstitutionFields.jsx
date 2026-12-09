import React, { useEffect, useMemo, useState } from 'react';
import { ShieldCheck, Info, CheckCircle2 } from 'lucide-react';
import { fetchInstitutions } from '../../api/auth';
import { useI18n } from '../../i18n';

export const EMPTY_INSTITUTION = { name: '', type: '', position: '', website: '', staff_page: '', staff_id: '', declaration: false };
export const INSTITUTION_TYPES = ['school', 'university', 'institute', 'private'];

let cache = null;
const domainOf = (email) => String(email || '').split('@')[1]?.toLowerCase() || '';
const FREE_MAIL = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'live.com', 'icloud.com', 'proton.me', 'protonmail.com'];

/** A teacher's workplace: school or university, its type, the teacher's position and optional evidence. A personal
 *  e-mail is accepted (most Sri Lankan schools publish no staff e-mail domain); an administrator then checks the
 *  evidence before the teacher is verified. The hints below show the teacher what the administrator will see. */
export default function TeacherInstitutionFields({ value, onChange, email, withDeclaration = false, disabled = false }) {
  const { t } = useI18n();
  const [known, setKnown] = useState(cache || []);
  useEffect(() => {
    if (cache) return;
    fetchInstitutions().then((r) => { cache = r.data.institutions || []; setKnown(cache); }).catch(() => {});
  }, []);
  const set = (k) => (e) => {
    const v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    const next = { ...value, [k]: v };
    // choosing a listed institution fills its type and website
    if (k === 'name') {
      const hit = known.find((i) => i.name.toLowerCase() === String(v).trim().toLowerCase());
      if (hit) {
        if (!value.type && hit.type) next.type = hit.type;
        if (!value.website && hit.domain) next.website = `https://www.${hit.domain}`;
      }
    }
    onChange(next);
  };

  const signals = useMemo(() => {
    const d = domainOf(email);
    const byDomain = d && known.find((i) => i.domain && (d === i.domain || d.endsWith(`.${i.domain}`)));
    const byName = known.find((i) => i.name.toLowerCase() === value.name.trim().toLowerCase());
    return { work: Boolean(byDomain), personal: FREE_MAIL.includes(d), listed: Boolean(byDomain || byName) };
  }, [email, value.name, known]);

  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500">{t('inst.why')}</p>
      <div>
        <label htmlFor="inst-name" className="label">{t('inst.name')}</label>
        <input id="inst-name" className="input" list="inst-known" maxLength={120} required disabled={disabled}
          placeholder={t('inst.namePh')} value={value.name} onChange={set('name')} />
        <datalist id="inst-known">{known.map((i) => <option key={i.name} value={i.name} />)}</datalist>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="inst-type" className="label">{t('inst.type')}</label>
          <select id="inst-type" className="input" required disabled={disabled} value={value.type} onChange={set('type')}>
            <option value="">—</option>
            {INSTITUTION_TYPES.map((k) => <option key={k} value={k}>{t(`inst.t.${k}`)}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="inst-position" className="label">{t('inst.position')}</label>
          <input id="inst-position" className="input" maxLength={80} required disabled={disabled}
            placeholder={t('inst.positionPh')} value={value.position} onChange={set('position')} />
        </div>
      </div>
      <details className="rounded-xl border border-slate-200 p-3" open={Boolean(value.website || value.staff_page || value.staff_id)}>
        <summary className="cursor-pointer text-sm font-semibold text-slate-700">{t('inst.evidence')}</summary>
        <p className="mt-1 text-xs text-slate-500">{t('inst.evidenceText')}</p>
        <div className="mt-3 space-y-3">
          <div>
            <label htmlFor="inst-website" className="label">{t('inst.website')}</label>
            <input id="inst-website" className="input" maxLength={200} disabled={disabled} placeholder="https://www.school.lk" value={value.website} onChange={set('website')} />
          </div>
          <div>
            <label htmlFor="inst-staff" className="label">{t('inst.staffPage')}</label>
            <input id="inst-staff" className="input" maxLength={300} disabled={disabled} placeholder="https://www.school.lk/staff" value={value.staff_page} onChange={set('staff_page')} />
          </div>
          <div>
            <label htmlFor="inst-id" className="label">{t('inst.staffId')}</label>
            <input id="inst-id" className="input" maxLength={60} disabled={disabled} value={value.staff_id} onChange={set('staff_id')} />
          </div>
        </div>
      </details>

      <ul className="space-y-1.5 text-xs">
        {signals.work ? (
          <li className="flex items-start gap-2 text-emerald-700"><CheckCircle2 size={14} className="mt-0.5 shrink-0" />{t('inst.sigWork')}</li>
        ) : signals.personal ? (
          <li className="flex items-start gap-2 text-slate-600"><Info size={14} className="mt-0.5 shrink-0" />{t('inst.sigPersonal')}</li>
        ) : null}
        {signals.listed && <li className="flex items-start gap-2 text-emerald-700"><CheckCircle2 size={14} className="mt-0.5 shrink-0" />{t('inst.sigListed')}</li>}
        <li className="flex items-start gap-2 text-slate-600"><ShieldCheck size={14} className="mt-0.5 shrink-0" />{t('inst.sigAdmin')}</li>
      </ul>

      {withDeclaration && (
        <label className="flex items-start gap-2.5 rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
          <input type="checkbox" className="mt-0.5 h-4 w-4 accent-brand-600" required disabled={disabled}
            checked={Boolean(value.declaration)} onChange={set('declaration')} />
          <span>{t('inst.declaration')}</span>
        </label>
      )}
    </div>
  );
}
