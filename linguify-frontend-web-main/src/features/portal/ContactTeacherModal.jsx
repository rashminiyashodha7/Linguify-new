import React, { useState } from 'react';
import { Mail, Send, CheckCircle, AlertCircle, X } from 'lucide-react';
import api from '../../api/apiInstance';
import { useI18n } from '../../i18n';

export default function ContactTeacherModal({ isOpen, onClose, defaultClassCode = '' }) {
  const { t } = useI18n();
  const [classCode, setClassCode] = useState(defaultClassCode);
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [status, setStatus] = useState('idle'); // 'idle' | 'loading' | 'success' | 'error'
  const [errorMsg, setErrorMsg] = useState('');

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus('loading');
    setErrorMsg('');
    try {
      await api.post(`${import.meta.env.VITE_PORTAL_SVC_URL || 'http://127.0.0.1:5005'}/api/portal/student/contact-teacher`,
        { class_code: classCode, subject, message });
      setStatus('success');
      setTimeout(() => { onClose(); setStatus('idle'); setSubject(''); setMessage(''); }, 2000);
    } catch (err) {
      setStatus('error');
      setErrorMsg(err.response?.data?.error || t('contact.failed'));
    }
  };

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 backdrop-blur-sm p-4" role="dialog" aria-modal="true">
      <div className="card w-full max-w-lg overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-50 text-brand-600"><Mail size={20} /></span>
            <h3 className="text-lg font-bold text-slate-900">{t('contact.title')}</h3>
          </div>
          <button onClick={onClose} className="btn-ghost !p-2" aria-label={t('common.close')}><X size={18} /></button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {status === 'success' ? (
            <div className="py-8 text-center">
              <CheckCircle className="mx-auto h-12 w-12 text-emerald-500" />
              <h4 className="mt-3 text-lg font-bold text-slate-900">{t('contact.sent')}</h4>
              <p className="mt-1 text-sm text-slate-500">{t('contact.sentText')}</p>
            </div>
          ) : (
            <>
              {status === 'error' && (
                <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                  <AlertCircle size={16} className="shrink-0" />{errorMsg}
                </div>
              )}
              <div>
                <label className="label" htmlFor="cc">{t('dash.joinCode')}</label>
                <input id="cc" value={classCode} onChange={(e) => setClassCode(e.target.value.toUpperCase())} required
                  placeholder="ABC123" className="input uppercase font-mono" />
              </div>
              <div>
                <label className="label" htmlFor="subj">{t('contact.subject')}</label>
                <input id="subj" value={subject} onChange={(e) => setSubject(e.target.value)} className="input"
                  placeholder={t('contact.subjectHint')} />
              </div>
              <div>
                <label className="label" htmlFor="msg">{t('contact.message')}</label>
                <textarea id="msg" rows={4} value={message} onChange={(e) => setMessage(e.target.value)} required className="input resize-none" />
              </div>
              <div className="flex justify-end gap-3 pt-1">
                <button type="button" onClick={onClose} className="btn-secondary">{t('common.cancel')}</button>
                <button type="submit" disabled={status === 'loading'} className="btn-primary">
                  <Send size={16} />{status === 'loading' ? t('common.loading') : t('common.send')}
                </button>
              </div>
            </>
          )}
        </form>
      </div>
    </div>
  );
}
