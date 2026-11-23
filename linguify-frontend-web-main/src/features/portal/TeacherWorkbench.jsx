import React, { useEffect, useState } from 'react';
import { ClipboardCheck, MessageSquare, Send, AlertTriangle } from 'lucide-react';
import { useI18n } from '../../i18n';

const PORTAL_SVC = import.meta.env?.VITE_PORTAL_SVC_URL || "http://localhost:5005";

const FLAG_TEXT = {
  scorer_disagreement: 'The AI scoring runs disagreed',
  unverified_quote: 'Feedback quoted words not found in the transcript',
  possible_injection: 'The learner may have tried to instruct the examiner',
  validation_unverified: 'The answer could not be checked automatically',
  off_topic: 'The answer may be off topic',
  capped_short_response: 'Score capped: very short answer',
};

const CRIT = { fluency_coherence: 'Fluency', lexical_resource: 'Vocabulary', grammar: 'Grammar' };

// Human in the loop: flagged answers wait for the teacher, whose decision replaces the AI score
function ReviewQueue({ token, onReviewed }) {
  const { t } = useI18n();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(null);
  const [score, setScore] = useState('');
  const [note, setNote] = useState('');
  const [message, setMessage] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/review-queue`, { headers: { Authorization: `Bearer ${token}` } });
      setItems(res.ok ? (await res.json()).items || [] : []);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { load(); }, []);

  const submit = async (item) => {
    const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/review/${item.id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ score: score === '' ? item.ai_score : Number(score), note }),
    });
    const data = await res.json();
    if (res.ok) {
      setMessage('Review saved. The learner now sees your score.');
      setOpen(null); setScore(''); setNote('');
      load();
      onReviewed && onReviewed();
    } else {
      setMessage(data.error || 'Could not save the review.');
    }
  };

  const scale = (item) => (String(item.pathway).toUpperCase() === 'IELTS' ? '0–9' : '0–100');

  return (
    <div className="card p-6">
      <div className="flex items-center gap-2 mb-1">
        <ClipboardCheck className="w-5 h-5 text-indigo-600" />
        <h2 className="section-title">{t('portal.reviewTitle')} ({items.length})</h2>
      </div>
      <p className="text-xs text-gray-500 mb-4">
        Answers the system was unsure about. Confirm the AI score or enter your own; your score replaces it.
      </p>
      {message && <div className="mb-3 text-sm text-indigo-700 bg-indigo-50 border border-indigo-100 rounded-lg p-2">{message}</div>}
      {loading ? (
        <div className="text-sm text-gray-500 py-6 text-center">Loading...</div>
      ) : items.length === 0 ? (
        <div className="text-sm text-gray-500 py-6 text-center bg-gray-50 rounded-lg border border-dashed border-gray-300">
          Nothing to review.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div key={item.id} className="border border-gray-200 rounded-lg p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm">
                  <span className="font-semibold text-gray-900">{item.email}</span>
                  <span className="text-gray-400"> · {item.class_name} · {String(item.part).replace('_', ' ')} · {item.timestamp?.slice(0, 10)}</span>
                </div>
                <span className="text-sm font-bold text-indigo-600">AI score {item.ai_score} ({scale(item)})</span>
              </div>
              <ul className="mt-2 space-y-1">
                {(item.flags || []).map((f) => (
                  <li key={f} className="text-xs text-amber-700 flex items-center gap-1">
                    <AlertTriangle className="w-3.5 h-3.5" /> {FLAG_TEXT[f] || f}
                  </li>
                ))}
              </ul>
              {open === item.id ? (
                <div className="mt-3 space-y-3 text-sm">
                  <div><span className="font-semibold text-gray-700">Question:</span> <span className="text-gray-600">{item.question}</span></div>
                  <div className="bg-gray-50 p-3 rounded-lg border border-gray-100 text-gray-700 whitespace-pre-wrap">{item.transcript}</div>
                  {item.criteria && (
                    <div className="flex flex-wrap gap-2 text-xs">
                      {Object.entries(CRIT).map(([k, label]) => (
                        <span key={k} className="px-2 py-1 bg-gray-100 rounded">{label}: <strong>{item.criteria[k]}</strong></span>
                      ))}
                      {item.score_spread != null && <span className="px-2 py-1 bg-gray-100 rounded">Run spread: <strong>{item.score_spread}</strong></span>}
                    </div>
                  )}
                  <div className="text-gray-600 italic">AI feedback: "{item.feedback}"</div>
                  <div className="flex flex-wrap gap-2 items-center">
                    <input type="number" step="0.5" value={score} onChange={(e) => setScore(e.target.value)}
                      placeholder={`Your score (${scale(item)})`} className="px-3 py-2 border border-gray-300 rounded-lg w-44" />
                    <input type="text" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note to the learner (optional)"
                      className="px-3 py-2 border border-gray-300 rounded-lg flex-1 min-w-[12rem]" />
                    <button onClick={() => submit(item)} className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-lg font-semibold">
                      {score === '' ? 'Confirm AI score' : 'Save my score'}
                    </button>
                  </div>
                </div>
              ) : (
                <button onClick={() => { setOpen(item.id); setScore(''); setNote(''); }} className="mt-2 text-xs font-bold text-indigo-600 hover:text-indigo-800">
                  Open answer →
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// Teacher quick feedback (thesis 3.6.7): learner messages with an in-app reply
function Inbox({ token, teacherId }) {
  const { t } = useI18n();
  const [items, setItems] = useState([]);
  const [drafts, setDrafts] = useState({});

  const load = async () => {
    if (!teacherId) return;
    const res = await fetch(`${PORTAL_SVC}/api/portal/student/inquiries/${teacherId}`, { headers: { Authorization: `Bearer ${token}` } });
    setItems(res.ok ? (await res.json()).inquiries || [] : []);
  };
  useEffect(() => { load(); }, [teacherId]);

  const reply = async (id) => {
    const res = await fetch(`${PORTAL_SVC}/api/portal/student/inquiries/${id}/reply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ reply: drafts[id] || '' }),
    });
    if (res.ok) { setDrafts((d) => ({ ...d, [id]: '' })); load(); }
  };

  return (
    <div className="card p-6">
      <div className="flex items-center gap-2 mb-4">
        <MessageSquare className="w-5 h-5 text-indigo-600" />
        <h2 className="section-title">{t('portal.messagesTitle')} ({items.filter((i) => !i.reply).length})</h2>
      </div>
      {items.length === 0 ? (
        <div className="text-sm text-gray-500 py-6 text-center bg-gray-50 rounded-lg border border-dashed border-gray-300">No messages yet.</div>
      ) : (
        <div className="space-y-3 max-h-[28rem] overflow-y-auto pr-1">
          {items.map((i) => (
            <div key={i.id} className="border border-gray-200 rounded-lg p-4 text-sm">
              <div className="flex justify-between gap-2 flex-wrap">
                <span className="font-semibold text-gray-900">{i.subject}</span>
                <span className="text-xs text-gray-400">{i.student_email} · {i.class_code} · {i.created_at?.slice(0, 10)}</span>
              </div>
              <p className="mt-2 text-gray-700 whitespace-pre-wrap">{i.message}</p>
              {i.reply ? (
                <div className="mt-3 p-3 bg-indigo-50 border border-indigo-100 rounded-lg text-indigo-900">
                  <span className="text-xs font-bold block mb-1">Your reply · {i.replied_at?.slice(0, 10)}</span>
                  <span className="whitespace-pre-wrap">{i.reply}</span>
                </div>
              ) : (
                <div className="mt-3 flex gap-2">
                  <input type="text" value={drafts[i.id] || ''} onChange={(e) => setDrafts((d) => ({ ...d, [i.id]: e.target.value }))}
                    placeholder="Write a short reply..." className="flex-1 px-3 py-2 border border-gray-300 rounded-lg" />
                  <button onClick={() => reply(i.id)} disabled={!drafts[i.id]}
                    className="px-3 py-2 bg-brand-600 hover:bg-brand-700 disabled:bg-gray-300 text-white rounded-lg flex items-center gap-1 font-semibold">
                    <Send className="w-4 h-4" /> Reply
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function TeacherWorkbench({ token, teacherId, onReviewed }) {
  return (
    <div className="mt-8 grid grid-cols-1 xl:grid-cols-2 gap-8">
      <ReviewQueue token={token} onReviewed={onReviewed} />
      <Inbox token={token} teacherId={teacherId} />
    </div>
  );
}
