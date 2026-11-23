import React from 'react';
import PublicLayout from '../../components/PublicLayout';

// Plain-language privacy notice and terms. Shown in English; a reviewed legal translation is future work.
const PRIVACY = {
  title: 'Privacy notice',
  updated: '21 November 2026',
  sections: [
    ['What we collect', 'Your name, email address, account type, optional country and interface language; your speaking answers while they are scored; the transcript, scores, measurements and feedback of each answer; class memberships and messages you send to teachers; and plan and payment records (card details are handled by PayHere, never by Linguify).'],
    ['Your recordings', 'A recording is used only to produce its transcript and is deleted as soon as the answer has been scored. We keep the transcript and scores so you can review your feedback and progress.'],
    ['How we use it', 'To score your answers, build your practice plan, show your progress to you and to the teachers of classes you join, and to run and improve the service. The scoring uses Google Gemini; transcripts are sent to it for that purpose only.'],
    ['Recruiters', 'Recruiters see a learner only if the learner is an adult and has switched on sharing in Privacy settings. Email addresses are masked. School students are never shown to recruiters.'],
    ['Your rights', 'Under Sri Lanka’s Personal Data Protection Act No. 9 of 2022 and similar laws elsewhere, you can ask to see, correct or erase your data. Erasure removes your account, scores, sessions, classes and messages from every part of the system; payment records are kept for accounting without your identity.'],
    ['Children', 'School students may use Linguify for learning. Their profiles are never shared with recruiters. Schools that enrol learners under 18 are responsible for obtaining guardian consent.'],
    ['Contact', 'For privacy requests contact the Linguify team through your school or the address shown on your plan receipt.'],
  ],
};

const TERMS = {
  title: 'Terms of use',
  updated: '21 November 2026',
  sections: [
    ['Practice estimates', 'Linguify scores are practice estimates aligned to the IELTS and CEFR descriptors for fluency, vocabulary and grammar. They are not official test results and pronunciation is not scored. Do not present them as an official certificate.'],
    ['Fair use', 'Answer in your own voice and words. Attempts to manipulate the scoring (for example by instructing the examiner) are detected, flagged and may lead to suspension.'],
    ['Accounts', 'Keep your password private. Teacher and recruiter accounts are approved by an administrator because they can see learner information, and must be used only for teaching or legitimate recruitment.'],
    ['Plans and payments', 'Paid plans are charged in Sri Lankan rupees through PayHere. Allowances reset each plan period. If a payment fails or is cancelled you are not charged.'],
    ['Availability', 'We aim to keep Linguify available but cannot guarantee uninterrupted service. Scores and feedback are provided as guidance, without warranty.'],
  ],
};

export default function LegalPage({ kind }) {
  const doc = kind === 'terms' ? TERMS : PRIVACY;
  return (
    <PublicLayout>
      <article className="container-page max-w-3xl py-16" lang="en">
        <div className="eyebrow">Linguify</div>
        <h1 className="mt-2 text-4xl font-extrabold text-slate-900">{doc.title}</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated {doc.updated}</p>
        <div className="mt-10 space-y-8">
          {doc.sections.map(([h, p]) => (
            <section key={h}>
              <h2 className="text-xl font-bold text-slate-900">{h}</h2>
              <p className="mt-2 leading-relaxed text-slate-600">{p}</p>
            </section>
          ))}
        </div>
      </article>
    </PublicLayout>
  );
}
