import React from 'react';
import { LineChart, Line, AreaChart, Area, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid, Brush } from 'recharts';

const TOOLTIP = { borderRadius: 14, border: '1px solid #e2e8f0', boxShadow: '0 12px 28px -12px rgba(15,23,42,.25)', fontSize: 12 };
import { TrendingUp, Activity } from 'lucide-react';
import { useI18n } from '../../i18n';
import { CardTitle } from '../learner/LearnerInsights';

export const CRITERIA = ['fluency_coherence', 'lexical_resource', 'grammar'];
const COLORS = { fluency_coherence: '#4f46e5', lexical_resource: '#8b5cf6', grammar: '#10b981' };
const BRUSH_FROM = 12; // with a longer history the learner can zoom in on part of it
export const isIelts = (pathway) => String(pathway || '').toUpperCase().includes('IELTS');

// every session from the first one, numbered, so two sessions on one day are two points
const rows = (history) => (history || []).map((s) => ({ n: s.n, date: s.date, score: Number(s.score), ...(s.criteria || {}) }));

function useTooltipLabel() {
  const { t } = useI18n();
  return (n, payload) => {
    const r = payload?.[0]?.payload;
    return r ? `${t('rep.session', { n })} · ${r.date}` : n;
  };
}

/** Overall score of every session, oldest to newest. */
export function ScoreHistoryChart({ block, height = 'h-56', bare = false }) {
  const { t } = useI18n();
  const label = useTooltipLabel();
  const ielts = isIelts(block?.pathway);
  const data = rows(block?.history);
  const chart = (
    <div className={height}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ left: -20, right: 8, top: 6 }}>
          <defs>
            <linearGradient id="score-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#6366f1" stopOpacity={0.35} />
              <stop offset="100%" stopColor="#6366f1" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="score-line" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#4f46e5" /><stop offset="100%" stopColor="#7c3aed" />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#eef2f7" strokeDasharray="4 4" vertical={false} />
          <XAxis dataKey="n" stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
          <YAxis domain={ielts ? [0, 9] : [0, 100]} stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
          <Tooltip labelFormatter={label} contentStyle={TOOLTIP} />
          <Area type="monotone" dataKey="score" name={t('rep.overall')} stroke="url(#score-line)" strokeWidth={3} fill="url(#score-fill)"
            dot={{ r: 3.5, fill: '#fff', stroke: '#4f46e5', strokeWidth: 2 }} activeDot={{ r: 6, fill: '#4f46e5', stroke: '#fff', strokeWidth: 2 }} />
          {data.length > BRUSH_FROM && <Brush dataKey="n" height={20} stroke="#a5b4fc" travellerWidth={8} />}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
  if (bare) return chart;
  return (
    <div className="card card-pad">
      <CardTitle icon={TrendingUp} right={<span className="text-xs text-slate-400">{t('dash.scale')}: {ielts ? '0–9' : '0–100'}</span>}>
        {t('dash.scoreHistory')}
      </CardTitle>
      {chart}
      <p className="mt-2 text-xs text-slate-400">{t('rep.chartNote', { n: data.length })}{data.length > BRUSH_FROM ? ` ${t('rep.zoom')}` : ''}</p>
    </div>
  );
}

/** Improvement index and the three criteria over every session. */
export function CriterionChart({ block }) {
  const { t } = useI18n();
  const label = useTooltipLabel();
  const ielts = isIelts(block?.pathway);
  const gain = block?.improvement_index;
  const data = rows(block?.history);
  const hasData = data.some((r) => CRITERIA.some((k) => r[k] !== undefined));
  return (
    <div className="card card-pad">
      <CardTitle icon={Activity} right={gain ? (
        <span className="text-right" title={gain.formula}>
          <span className="block text-xs text-slate-500">{t('dash.improvementIndex')}</span>
          <span className={`text-lg font-bold ${gain.value >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
            {gain.value >= 0 ? '+' : ''}{Math.round(gain.value * 100)}%
          </span>
          <span className="text-xs text-slate-400"> ({gain.first} → {gain.latest})</span>
        </span>
      ) : null}>{t('dash.criterionProgress')}</CardTitle>
      {hasData ? (
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ left: -20, right: 8 }}>
              <CartesianGrid stroke="#eef2f7" strokeDasharray="4 4" vertical={false} />
              <XAxis dataKey="n" stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
              <YAxis domain={ielts ? [0, 9] : [0, 100]} stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
              <Tooltip labelFormatter={label} contentStyle={TOOLTIP} />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
              {CRITERIA.map((k) => (
                <Line key={k} type="monotone" dataKey={k} name={t(`crit.${k}`)} stroke={COLORS[k]} strokeWidth={2.5} dot={{ r: 2.5 }} connectNulls />
              ))}
              {data.length > BRUSH_FROM && <Brush dataKey="n" height={20} stroke="#a5b4fc" travellerWidth={8} />}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : <p className="py-10 text-center text-sm text-slate-500">{t('dash.criteriaEmpty')}</p>}
      <div className="mt-4 space-y-1 text-sm text-slate-600">
        {!gain && <p>{t('dash.improvementNeedsTwo')}</p>}
        {block?.weakest_criterion && <p>{t('dash.focusArea', { criterion: t(`crit.${block.weakest_criterion}`) })}</p>}
      </div>
    </div>
  );
}
