import React from 'react';
import { CheckCircle2, HelpCircle, AlertCircle } from 'lucide-react';

/**
 * Maps a numeric score and pathway to official Cambridge/CEFR badges.
 * Official IELTS alignment:
 *  - 7.5+ : C2 / C1 (Advanced / Expert)
 *  - 6.0 - 7.0 : B2 / C1 (Competent / Good User)
 *  - 4.0 - 5.5 : B1 (Limited User)
 *  - 3.0 - 3.5 : A2 (Basic User)
 */
export const formatStudentCompetency = (score, pathway) => {
  const numScore = parseFloat(score) || 0;
  const pathwayUpper = (pathway || 'CEFR').toUpperCase();

  // ----------------------------------------------------
  // 1. IELTS PATHWAY
  // ----------------------------------------------------
  if (pathwayUpper.includes('IELTS')) {
    // Normalizes 0–100 scaled scores back down to 0.0–9.0 band scale
    const band = numScore > 9 ? (numScore / 100) * 9 : numScore;
    const formattedBand = `Band ${band.toFixed(1)}`;

    if (band >= 8.0) {
      return { 
        primary: formattedBand, 
        badge: 'C2 • Expert', 
        color: 'bg-emerald-50 text-emerald-700 border-emerald-200' 
      };
    }
    if (band >= 6.5) {
      return { 
        primary: formattedBand, 
        badge: 'C1 • Advanced', 
        color: 'bg-emerald-50 text-emerald-700 border-emerald-200' 
      };
    }
    if (band >= 5.5) {
      return { 
        primary: formattedBand, 
        badge: 'B2 • Competent', 
        color: 'bg-blue-50 text-blue-700 border-blue-200' 
      };
    }
    if (band >= 4.0) {
      // Band 4.0 - 5.0 maps to B1 (Limited User)
      return { 
        primary: formattedBand, 
        badge: 'B1 • Limited', 
        color: 'bg-amber-50 text-amber-700 border-amber-200' 
      };
    }
    if (band >= 3.0) {
      return { 
        primary: formattedBand, 
        badge: 'A2 • Basic', 
        color: 'bg-orange-50 text-orange-700 border-orange-200' 
      };
    }
    return { 
      primary: formattedBand, 
      badge: 'A1 • Beginner', 
      color: 'bg-red-50 text-red-700 border-red-200' 
    };
  }

  // ----------------------------------------------------
  // 2. CEFR PATHWAY
  // ----------------------------------------------------
  if (numScore >= 85 || numScore === 6) {
    return { primary: 'Level C2', badge: 'Mastery', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  }
  if (numScore >= 70 || numScore === 5) {
    return { primary: 'Level C1', badge: 'Effective', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  }
  if (numScore >= 55 || numScore === 4) {
    return { primary: 'Level B2', badge: 'Vantage', color: 'bg-blue-50 text-blue-700 border-blue-200' };
  }
  if (numScore >= 40 || numScore === 3) {
    return { primary: 'Level B1', badge: 'Threshold', color: 'bg-amber-50 text-amber-700 border-amber-200' };
  }
  return { primary: 'Level A2', badge: 'Basic', color: 'bg-red-50 text-red-700 border-red-200' };
};

/**
 * Returns a status badge based on pathway and score.
 * Band 4.0 & 5.0 are flagged as 'YELLOW' (Practice Needed), NOT Critical Gaps.
 */
export const getStatusBadge = (statusColor, score = 0, pathway = 'IELTS') => {
  const numScore = parseFloat(score) || 0;
  const pathwayUpper = (pathway || 'CEFR').toUpperCase();

  let resolvedStatus = (statusColor || '').toUpperCase();

  // Override or compute if missing/inconsistent
  if (pathwayUpper.includes('IELTS')) {
    const band = numScore > 9 ? (numScore / 100) * 9 : numScore;
    if (band >= 6.0) resolvedStatus = 'GREEN';
    else if (band >= 4.0) resolvedStatus = 'YELLOW'; // Band 4.0 & 5.0 need practice, not critical
    else resolvedStatus = 'RED';
  } else {
    if (numScore >= 55) resolvedStatus = 'GREEN';
    else if (numScore >= 40) resolvedStatus = 'YELLOW';
    else resolvedStatus = 'RED';
  }

  switch (resolvedStatus) {
    case 'GREEN':
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-green-100 text-green-800 border border-green-200 whitespace-nowrap">
          <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-green-600" /> On Track
        </span>
      );
    case 'YELLOW':
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200 whitespace-nowrap">
          <HelpCircle className="w-3.5 h-3.5 mr-1 text-amber-600" /> Practice Needed
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 text-red-800 border border-red-200 whitespace-nowrap">
          <AlertCircle className="w-3.5 h-3.5 mr-1 text-red-600" /> Critical Gaps
        </span>
      );
  }
};