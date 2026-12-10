import React, { useState } from 'react';
import { BarChart, Bar, AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Users, Clock, Mic, Banknote, AlertTriangle, Building2, Flag, Mail, Lock, ChevronRight, FlaskConical, BadgeCheck } from 'lucide-react';
import { Stat, Panel, Segmented, useFormat, last30Days } from './ui';

const LANG_NAMES = { en: 'English', si: 'සිංහල', ta: 'தமிழ்' };

function Trend({ data, dataKey, color, kind = 'bar', money }) {
  const { lkr } = useFormat();
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        {kind === 'area' ? (
          <AreaChart data={data} margin={{ left: money ? 10 : -20, right: 8 }}>
            <defs>
              <linearGradient id={`g-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.3} /><stop offset="100%" stopColor={color} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#f1f5f9" vertical={false} />
            <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} interval={4} />
            <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} tickFormatter={money ? (v) => Number(v).toLocaleString('en-LK') : undefined} />
            <Tooltip contentStyle={{ borderRadius: 12 }} formatter={money ? (v) => lkr(v) : undefined} />
            <Area type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2} fill={`url(#g-${dataKey})`} isAnimationActive={false} />
          </AreaChart>
        ) : (
          <BarChart data={data} margin={{ left: -20, right: 8 }}>
            <CartesianGrid stroke="#f1f5f9" vertical={false} />
            <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} interval={4} />
            <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
            <Tooltip contentStyle={{ borderRadius: 12 }} />
            <Bar dataKey={dataKey} fill={color} radius={[6, 6, 0, 0]} isAnimationActive={false} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export default function OverviewTab({ data, onOpenTab }) {
  const { t, lkr, role, num } = useFormat();
  const [trend, setTrend] = useState('answers');
  const u = data.users || {}, l = data.learning || {}, b = data.billing || {}, q = data.questions || {};
  const levels = Object.entries(l.level_distribution || {}).map(([level, n]) => ({ level, learners: n }));
  const trends = {
    answers: { data: last30Days(l.per_day_30d, 'answers'), key: 'answers', color: '#4f46e5' },
    signups: { data: last30Days(u.signups_30d, 'users'), key: 'users', color: '#10b981', kind: 'area' },
    revenue: { data: last30Days(b.revenue_per_day_30d, 'revenue'), key: 'revenue', color: '#8b5cf6', kind: 'area', money: true },
  };
  const tr = trends[trend];

  return (
    <div className="space-y-6">
      {data.settings?.billing_dev_mode && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <div><strong>{t('pay.adm.demoBannerTitle')}</strong> {t('pay.adm.demoText')}</div>
        </div>
      )}
      {data.settings?.pilot_no_limits && (
        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-700 shadow-card">
          <FlaskConical size={18} className="mt-0.5 shrink-0 text-slate-500" />
          <div><strong className="text-slate-900">{t('site.pilotAdminTitle')}</strong> {t('site.pilotAdminText')}</div>
        </div>
      )}
      <section aria-label={t('site.actionNeeded')}>
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{t('site.actionNeeded')}</h2>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[
            { icon: Clock, label: t('admin.statPending'), n: u.by_status?.pending || 0, go: () => onOpenTab('users', { status: 'pending' }) },
            { icon: Building2, label: t('site.orgWaiting'), n: u.verification_waiting || 0, go: () => onOpenTab('users', { verification: 'waiting' }) },
            { icon: Flag, label: t('site.reportsOpen'), n: data.classes?.reports_open || 0, go: () => onOpenTab('classes', { view: 'reports' }) },
            { icon: Mail, label: t('site.contactNew'), n: data.contact_new || 0, go: () => onOpenTab('feedback', { view: 'contact' }) },
          ].map(({ icon: Icon, label, n, go }) => (
            <button key={label} onClick={go} className={`card flex items-center gap-3 p-4 text-left transition-colors hover:border-slate-300 ${n ? 'border-l-4 !border-l-amber-500' : ''}`}>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500"><Icon size={14} className="shrink-0" />{label}</div>
                <div className={`mt-1 text-2xl font-bold ${n ? 'text-slate-900' : 'text-slate-400'}`}>{n}</div>
              </div>
              <ChevronRight size={16} className="shrink-0 text-slate-400" />
            </button>
          ))}
        </div>
      </section>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={Users} label={t('admin.statUsers')} value={num(u.total_users)} hint={t('admin.statUsersHint', { n: u.active_7d ?? 0 })} />
        <Stat icon={BadgeCheck} label={t('site.verifiedStaff')} value={num(u.org_verified ?? 0)} hint={t('site.verifiedStaffHint')} tone="green" />
        <Stat icon={Mic} label={t('admin.statAssessments')} value={num(l.assessments)} hint={t('admin.statAssessmentsHint', { n: l.answers_30d ?? 0 })} tone="violet" />
        <Stat icon={Banknote} label={t('admin.statRevenue')} value={lkr(b.revenue_30d)}
          hint={t('admin.statRevenueHint', { total: lkr(b.revenue_total), demo: b.demo_orders || 0 })} tone="green" />
      </div>

      <Panel title={t('admin.trends')} right={
        <Segmented value={trend} onChange={setTrend} options={[
          { value: 'answers', label: t('admin.trendAnswers') },
          { value: 'signups', label: t('admin.trendSignups') },
          { value: 'revenue', label: t('admin.trendRevenue') },
        ]} />}>
        <Trend data={tr.data} dataKey={tr.key} color={tr.color} kind={tr.kind} money={tr.money} />
      </Panel>

      <div className="grid gap-6 lg:grid-cols-3">
        <Panel title={t('admin.levels')}>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={levels} margin={{ left: -20 }}>
                <XAxis dataKey="level" stroke="#94a3b8" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ borderRadius: 12 }} />
                <Bar dataKey="learners" name={t('admin.learners')} fill="#8b5cf6" radius={[6, 6, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title={t('admin.byRole')}>
          <ul className="space-y-2.5">
            {Object.entries(u.by_role || {}).map(([r, n]) => (
              <li key={r} className="flex items-center justify-between text-sm">
                <span className="text-slate-600">{role(r)}</span><span className="font-bold text-slate-900">{n}</span>
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-slate-100 pt-4">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">{t('admin.uiLanguage')}</div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(u.by_language || {}).map(([k, n]) => <span key={k} className="badge-gray">{LANG_NAMES[k] || t('admin.notSet')}: {n}</span>)}
            </div>
          </div>
        </Panel>
        <Panel title={t('admin.countries')}>
          <ul className="space-y-2 text-sm">
            {(u.by_country || []).map((c) => (
              <li key={c.country} className="flex justify-between gap-3">
                <span className="text-slate-600">{c.country === 'Not given' ? t('admin.notGiven') : c.country}</span><span className="font-semibold">{c.users}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title={t('admin.classesAndPlans')}>
          <ul className="space-y-2 text-sm">
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.classrooms')}</span><span className="font-semibold">{data.classes?.classrooms}</span></li>
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.messagesUnanswered')}</span><span className="font-semibold">{data.classes?.messages} ({data.classes?.unanswered})</span></li>
            <li className="flex items-center justify-between"><span className="flex items-center gap-1.5 text-slate-600"><Lock size={13} />{t('site.encryptedAtRest')}</span><span className={data.privacy?.messages_encrypted ? 'badge-green' : 'badge-amber'}>{data.privacy?.messages_encrypted ? t('site.on') : t('site.off')}</span></li>
            {Object.entries(b.active_subscriptions || {}).map(([plan, n]) => (
              <li key={plan} className="flex justify-between"><span className="text-slate-600">{t('admin.activePlan', { plan })}</span><span className="font-semibold">{n}</span></li>
            ))}
          </ul>
        </Panel>
        <Panel title={t('admin.usage30d')}>
          <ul className="space-y-2 text-sm">
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.usageAssessment')}</span><span className="font-semibold">{b.usage_30d?.assessment || 0}</span></li>
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.usageCandidate')}</span><span className="font-semibold">{b.usage_30d?.candidate_view || 0}</span></li>
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.questionTasks')}</span><span className="font-semibold">{q.tasks ?? '—'}</span></li>
            <li className="flex justify-between"><span className="text-slate-600">{t('admin.learnersAssessed')}</span><span className="font-semibold">{l.learners_assessed ?? '—'}</span></li>
          </ul>
        </Panel>
      </div>
    </div>
  );
}
