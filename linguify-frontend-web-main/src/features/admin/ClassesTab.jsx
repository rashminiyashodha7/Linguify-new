import React, { useEffect, useState } from 'react';
import { School, MessageSquare, ChevronDown, ChevronUp, BadgeCheck, Search, Lock, ShieldAlert, Eye, Flag } from 'lucide-react';
import { fetchClasses, fetchClassStudents, fetchMessages, fetchMessageReports, openReportedMessage, resolveMessageReport } from '../../api/admin';
import { Panel, Segmented, Table, Empty, Loading, Notice, Modal, useFormat } from './ui';

function Students({ code, onOpenUser }) {
  const { t, status } = useFormat();
  const [rows, setRows] = useState(null);
  useEffect(() => { fetchClassStudents(code).then((r) => setRows(r.data.students)).catch(() => setRows([])); }, [code]);
  if (!rows) return <div className="py-4 text-sm text-slate-500">{t('common.loading')}</div>;
  if (!rows.length) return <div className="py-4 text-sm text-slate-500">{t('admin.noStudents')}</div>;
  return (
    <ul className="divide-y divide-slate-100 text-sm">
      {rows.map((s) => (
        <li key={s.id}>
          <button onClick={() => onOpenUser(s.id)} className="flex w-full flex-wrap items-center justify-between gap-2 py-2 text-left hover:bg-slate-50">
            <span><span className="font-semibold text-slate-900">{s.full_name || s.email}</span> <span className="text-slate-400">{s.email}</span></span>
            <span className="flex items-center gap-2">
              {s.status !== 'active' && <span className="badge-gray">{status(s.status)}</span>}
              {s.pending_review > 0 && <span className="badge-amber">{t('admin.toReview', { n: s.pending_review })}</span>}
              <span className="text-xs text-slate-500">{t('admin.assessmentsN', { n: s.total_sessions })}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

function ClassList({ onOpenUser }) {
  const { t, date } = useFormat();
  const [rows, setRows] = useState(null);
  const [open, setOpen] = useState(null);
  const [q, setQ] = useState('');
  useEffect(() => { fetchClasses().then((r) => setRows(r.data.classes)).catch(() => setRows(false)); }, []);
  if (rows === false) return <Notice tone="red">{t('admin.loadFailed')}</Notice>;
  if (!rows) return <Loading />;
  const needle = q.trim().toLowerCase();
  const shown = rows.filter((c) => !needle || [c.class_name, c.class_code, c.teacher_email, c.teacher_name].some((v) => (v || '').toLowerCase().includes(needle)));
  return (
    <>
      <div className="relative mb-4">
        <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
        <input className="input pl-10" placeholder={t('admin.searchClasses')} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {shown.length === 0 ? <Empty>{t('admin.noClasses')}</Empty> : (
        <div className="space-y-2">
          {shown.map((c) => (
            <div key={c.id} className="rounded-lg border border-slate-200">
              <button onClick={() => setOpen(open === c.class_code ? null : c.class_code)} className="flex w-full flex-wrap items-center justify-between gap-3 p-4 text-left">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 font-semibold text-slate-900">{c.class_name}<span className="badge-gray font-mono">{c.class_code}</span>
                    {c.institution_licence && <span className="badge-green"><BadgeCheck size={12} />{t('admin.licensed')}</span>}</div>
                  <div className="mt-0.5 text-xs text-slate-500">{t('admin.teacherCreated', { teacher: c.teacher_name || c.teacher_email, date: date(c.created_at) })}</div>
                </div>
                <div className="flex items-center gap-3 text-sm">
                  <span><strong>{c.students}</strong> <span className="text-slate-500">{t('admin.colStudents').toLowerCase()}</span></span>
                  <span><strong>{c.messages}</strong> <span className="text-slate-500">{t('admin.msgs')}</span>{c.unanswered > 0 && <span className="ml-1 badge-amber">{t('admin.unansweredN', { n: c.unanswered })}</span>}</span>
                  {open === c.class_code ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </div>
              </button>
              {open === c.class_code && (
                <div className="border-t border-slate-100 px-4 pb-3">
                  {c.description && <p className="pt-3 text-sm text-slate-500">{c.description}</p>}
                  <button onClick={() => onOpenUser(c.teacher_id)} className="mt-3 text-xs font-semibold text-brand-700 hover:underline">{t('admin.openTeacher')} →</button>
                  <Students code={c.class_code} onOpenUser={onOpenUser} />
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  );
}

/** Conversations are private and encrypted: the administrator sees who, which class, when and how many messages. */
function MessageList() {
  const { t, dateTime } = useFormat();
  const [status, setStatus] = useState('unanswered');
  const [rows, setRows] = useState(null);
  useEffect(() => { setRows(null); fetchMessages(status).then((r) => setRows(r.data.messages)).catch(() => setRows(false)); }, [status]);
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="flex max-w-2xl items-start gap-2 text-sm text-slate-600"><Lock size={15} className="mt-0.5 shrink-0 text-slate-400" />{t('site.adminMsgPrivate')}</p>
        <Segmented value={status} onChange={setStatus} options={[
          { value: 'unanswered', label: t('admin.unanswered') }, { value: 'answered', label: t('admin.answered') }, { value: '', label: t('admin.all') },
        ]} />
      </div>
      {rows === false ? <Notice tone="red">{t('admin.loadFailed')}</Notice> : !rows ? <Loading /> : (
        <Table rows={rows} empty={t('admin.noMessages')} columns={[
          { key: 'class', label: t('site.colClass'), render: (m) => <span className="font-medium text-slate-900">{m.class_name || m.class_code}</span> },
          { key: 'student_email', label: t('site.colLearner') },
          { key: 'teacher_email', label: t('site.colTeacher'), render: (m) => m.teacher_email || '—' },
          { key: 'count', label: t('site.colMessages'), className: 'text-right', render: (m) => m.count },
          { key: 'last', label: t('site.colLast'), render: (m) => <span className="whitespace-nowrap text-slate-500">{dateTime(m.last_message_at)}</span> },
          { key: 'answered', label: t('admin.colStatus'), render: (m) => (m.answered ? <span className="badge-green">{t('admin.answered')}</span> : <span className="badge-amber">{t('admin.waitingForTeacher')}</span>) },
        ]} />
      )}
    </>
  );
}

const REPORT_BADGE = { open: 'badge-amber', upheld: 'badge-red', dismissed: 'badge-gray' };

/** Reported messages: the one reported message can be opened (audited); the rest of the conversation stays private. */
function ReportList({ onOpenUser }) {
  const { t, dateTime, role } = useFormat();
  const [rows, setRows] = useState(null);
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => fetchMessageReports().then((r) => setRows(r.data.reports)).catch(() => setRows(false));
  useEffect(() => { load(); }, []);
  const view = async (r) => {
    setOpen({ report: r, loading: true });
    try { const res = await openReportedMessage(r.id); setOpen({ report: r, ...res.data }); } catch { setOpen({ report: r, error: true }); }
  };
  const decide = async (status) => {
    setBusy(true);
    await resolveMessageReport(open.report.id, status).catch(() => {});
    setBusy(false); setOpen(null); load();
  };
  if (rows === false) return <Notice tone="red">{t('admin.loadFailed')}</Notice>;
  if (!rows) return <Loading />;
  return (
    <>
      <p className="mb-4 flex max-w-2xl items-start gap-2 text-sm text-slate-600"><ShieldAlert size={15} className="mt-0.5 shrink-0 text-slate-400" />{t('site.adminReportsIntro')}</p>
      <Table rows={rows} empty={t('site.noReports')} columns={[
        { key: 'created_at', label: t('site.colReported'), render: (r) => <span className="whitespace-nowrap text-slate-500">{dateTime(r.created_at)}</span> },
        { key: 'reason', label: t('site.reportReason'), render: (r) => t(`site.reason.${r.reason}`) },
        { key: 'reporter', label: t('site.colReporter'), render: (r) => <button onClick={() => onOpenUser(r.reporter.id)} className="text-left hover:underline">{r.reporter.name || r.reporter.email}<span className="block text-xs text-slate-500">{role(r.reporter.role)}</span></button> },
        { key: 'reported', label: t('site.colReportedUser'), render: (r) => <button onClick={() => onOpenUser(r.reported.id)} className="text-left hover:underline">{r.reported.name || r.reported.email}<span className="block text-xs text-slate-500">{role(r.reported.role)}</span></button> },
        { key: 'status', label: t('admin.colStatus'), render: (r) => <span className={REPORT_BADGE[r.status] || 'badge-gray'}>{t(`site.rs.${r.status}`)}</span> },
        { key: 'open', label: '', className: 'text-right', render: (r) => <button onClick={() => view(r)} className="btn-secondary btn-sm"><Eye size={14} />{t('site.openReported')}</button> },
      ]} />
      {open && (
        <Modal title={t('site.reportedMessage')} onClose={() => setOpen(null)}>
          {open.loading ? <Loading /> : open.error ? <Notice tone="red">{t('admin.loadFailed')}</Notice> : (
            <div className="space-y-4 text-sm">
              <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">{t('site.auditNote')}</p>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t('site.reportedMessage')} · {dateTime(open.message.created_at)}{open.message.deleted_by_sender ? ` · ${t('site.deletedBySender')}` : ''}</p>
                <blockquote className="mt-1 whitespace-pre-wrap rounded-lg border border-slate-200 bg-white px-3 py-2 text-slate-800">{open.message.body}</blockquote>
              </div>
              {open.detail && <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t('site.reportDetail')}</p><p className="mt-1 text-slate-700">{open.detail}</p></div>}
              {open.report.status === 'open' ? (
                <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-4">
                  <button disabled={busy} onClick={() => decide('dismissed')} className="btn-secondary">{t('site.dismiss')}</button>
                  <button disabled={busy} onClick={() => decide('upheld')} className="btn-danger">{t('site.uphold')}</button>
                </div>
              ) : <p className="text-xs text-slate-500">{t(`site.rs.${open.report.status}`)}</p>}
              <p className="text-xs text-slate-500">{t('site.upholdHint')}</p>
            </div>
          )}
        </Modal>
      )}
    </>
  );
}

export default function ClassesTab({ onOpenUser, initialView }) {
  const { t } = useFormat();
  const [view, setView] = useState(initialView || 'classes');
  const Icon = { classes: School, messages: MessageSquare, reports: Flag }[view];
  return (
    <Panel title={<span className="flex items-center gap-2"><Icon size={20} className="text-slate-500" />{t('admin.tabClasses')}</span>}
      right={<Segmented value={view} onChange={setView} options={[{ value: 'classes', label: t('admin.classrooms') }, { value: 'messages', label: t('admin.messages') }, { value: 'reports', label: t('site.reportsTab') }]} />}>
      {view === 'classes' && <ClassList onOpenUser={onOpenUser} />}
      {view === 'messages' && <MessageList />}
      {view === 'reports' && <ReportList onOpenUser={onOpenUser} />}
    </Panel>
  );
}
