import React, { useEffect, useState } from 'react';
import { School, ShieldCheck, Clock, Loader2 } from 'lucide-react';
import { getOrganisation, saveOrganisation } from '../../api/auth';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import TeacherInstitutionFields, { EMPTY_INSTITUTION } from '../auth/TeacherInstitutionFields';

/** Settings > Institution (teachers): where they teach, and how far an administrator has verified it. Learners see
 *  the verified badge, institution and position on the class card before they share any answers. */
export default function InstitutionPanel() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [org, setOrg] = useState(null);
  const [form, setForm] = useState(EMPTY_INSTITUTION);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const load = () => getOrganisation().then((r) => {
    const o = r.data.organisation || {};
    setOrg(o);
    setForm({ ...EMPTY_INSTITUTION, name: o.name || '', type: o.type || '', position: o.position || '', website: o.website || '',
      staff_page: o.staff_page || '', staff_id: o.registration || '', declaration: Boolean(o.declared_at) });
  }).catch(() => setOrg({}));
  useEffect(() => { load(); }, []);
  if (!org) return <div className="card p-6"><div className="skeleton h-40" /></div>;
  const save = async (e) => {
    e.preventDefault();
    setBusy(true); setMsg(null);
    try {
      const r = await saveOrganisation(form);
      setOrg(r.data.organisation || org);
      setMsg({ ok: true, text: t('inst.saved') });
    } catch (err) {
      setMsg({ ok: false, text: err.response?.data?.error || t('chat.failed') });
    }
    setBusy(false);
  };
  return (
    <div className="card p-6">
      <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900"><School size={19} className="text-brand-600" />{t('inst.title')}</h2>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {org.verified ? <span className="badge-green"><ShieldCheck size={13} />{t('inst.verified')}{org.verified_at ? ` · ${new Date(org.verified_at).toLocaleDateString()}` : ''}</span>
          : org.submitted ? <span className="badge-amber"><Clock size={13} />{t('inst.waiting')}</span> : <span className="badge-gray">{t('inst.notSubmitted')}</span>}
        {org.known && <span className="badge-green">{t('inst.listedAs', { name: org.known.name })}</span>}
        {org.domain_match && <span className="badge-green">{t('inst.domainMatch')}</span>}
      </div>
      <form onSubmit={save} className="mt-5 max-w-2xl space-y-4">
        <TeacherInstitutionFields value={form} onChange={setForm} email={user?.email} withDeclaration />
        <div className="flex flex-wrap items-center gap-3">
          <button disabled={busy} className="btn-primary btn-sm">{busy && <Loader2 size={15} className="animate-spin" />}{t('inst.save')}</button>
          <span className={`text-xs ${msg ? (msg.ok ? 'text-emerald-700' : 'text-red-700') : 'text-slate-500'}`}>
            {msg ? msg.text : org.verified ? t('inst.changeNote') : ''}
          </span>
        </div>
      </form>
    </div>
  );
}
