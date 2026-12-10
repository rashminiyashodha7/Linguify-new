import React, { useCallback, useEffect, useState } from 'react';
import useLiveRefresh from '../../utils/live';
import { useSearchParams } from 'react-router-dom';
import {
  LayoutDashboard, Users, CreditCard, ShieldCheck, Server, RefreshCw, School, BookOpen, History,
  MessageSquareHeart,
} from 'lucide-react';
import AppShell, { PageHeader } from '../../components/AppShell';
import { fetchOverview } from '../../api/admin';
import { useAuth } from '../../context/AuthContext';
import { Notice, Loading, useFormat } from './ui';
import OverviewTab from './OverviewTab';
import UsersTab from './UsersTab';
import UserDetail from './UserDetail';
import ClassesTab from './ClassesTab';
import PaymentsTab from './PaymentsTab';
import QuestionsTab from './QuestionsTab';
import ActivityTab from './ActivityTab';
import FeedbackTab from './FeedbackTab';
import { QualityTab, SystemTab } from './HealthTabs';

const TABS = [
  { id: 'overview', key: 'admin.tabOverview', icon: LayoutDashboard },
  { id: 'users', key: 'admin.tabUsers', icon: Users },
  { id: 'classes', key: 'admin.tabClasses', icon: School },
  { id: 'payments', key: 'admin.tabPayments', icon: CreditCard },
  { id: 'questions', key: 'admin.tabQuestions', icon: BookOpen },
  { id: 'quality', key: 'admin.tabQuality', icon: ShieldCheck },
  { id: 'feedback', key: 'ux.fbTab', icon: MessageSquareHeart },
  { id: 'activity', key: 'admin.tabActivity', icon: History },
  { id: 'system', key: 'admin.tabSystem', icon: Server },
];

export default function AdminDashboard() {
  const { user } = useAuth();
  const { t } = useFormat();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((x) => x.id === params.get('tab')) ? params.get('tab') : 'overview';
  const openUserId = params.get('user');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [userFilters, setUserFilters] = useState({});
  const [refreshKey, setRefreshKey] = useState(0);

  const load = useCallback(() => {
    setError('');
    fetchOverview().then((r) => setData(r.data)).catch(() => setError(t('admin.overviewFailed')));
  }, [t]);
  useEffect(() => { load(); }, [load]);
  // new sign-ups, verification requests and contact messages appear without reloading: every 30 seconds while
  // the tab is visible, and at once when the tab gets focus or a new notification arrives
  useLiveRefresh(load, [load]);
  useEffect(() => {
    const id = setInterval(() => document.visibilityState === 'visible' && load(), 30000);
    return () => clearInterval(id);
  }, [load]);

  // the tab and the open user are kept in the address, so a refresh or the back button keeps the place
  const update = (changes) => {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setParams(next);
  };
  const openTab = (id, filters) => {
    if (id === 'users') setUserFilters(filters || {});
    update({ tab: id === 'overview' ? null : id, view: filters?.view || null });
  };
  const openUser = (id) => update({ user: id });
  const closeUser = (message) => { update({ user: null }); if (message) { setNotice(message); setRefreshKey((k) => k + 1); } };
  const refresh = () => { load(); setRefreshKey((k) => k + 1); };

  const badges = {
    users: (data?.users?.by_status?.pending || 0) + (data?.users?.verification_waiting || 0),
    classes: data?.classes?.reports_open,
    feedback: data?.contact_new,
  };
  // the navigation pane shows the same counts beside its sections
  useEffect(() => {
    window.dispatchEvent(new CustomEvent('linguify:admin-badges', { detail: badges }));
  }, [badges.users, badges.classes, badges.feedback]);

  return (
    <AppShell wide>
      <PageHeader eyebrow={t('admin.eyebrow')} title={t('admin.title')} subtitle={t('admin.subtitle')}
        actions={<button onClick={refresh} className="btn-secondary"><RefreshCw size={16} />{t('admin.refresh')}</button>} />
      {/* the sections are in the navigation pane (AppShell); on phones a row of tabs */}
      <div className="tabbar mb-6 lg:hidden" role="tablist">
        {TABS.map(({ id, key, icon: Icon }) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => openTab(id)} className={`tab ${tab === id ? 'tab-active' : ''}`}>
            <Icon size={15} />{t(key)}{badges[id] > 0 && <span className="tab-count-alert">{badges[id]}</span>}
          </button>
        ))}
      </div>
      <div>
        <div className="min-w-0" key={refreshKey}>
          <Notice tone="green" onClose={() => setNotice('')}>{notice}</Notice>
          {error && <Notice tone="red">{error}</Notice>}
          {['overview', 'quality', 'system'].includes(tab) && !data && !error && <Loading />}
          {data && tab === 'overview' && <OverviewTab data={data} onOpenTab={openTab} />}
          {tab === 'users' && <UsersTab me={user?.id} initialFilters={userFilters} onOpenUser={openUser} onChanged={load} />}
          {tab === 'classes' && <ClassesTab onOpenUser={openUser} initialView={params.get('view')} key={params.get('view') || 'cl'} />}
          {tab === 'payments' && <PaymentsTab onOpenUser={openUser} />}
          {tab === 'questions' && <QuestionsTab stats={data?.questions} />}
          {data && tab === 'quality' && <QualityTab data={data} onOpenTab={openTab} />}
          {tab === 'feedback' && <FeedbackTab onOpenUser={openUser} initialView={params.get('view')} key={params.get('view') || 'fb'} />}
          {tab === 'activity' && <ActivityTab />}
          {data && tab === 'system' && <SystemTab data={data} onChanged={load} />}
        </div>
      </div>
      {openUserId && <UserDetail userId={openUserId} me={user?.id} onClose={closeUser} onChanged={load} />}
    </AppShell>
  );
}
