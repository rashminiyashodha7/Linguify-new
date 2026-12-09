import React from 'react';
import PublicLayout from '../../components/PublicLayout';

// Plain-language privacy notice and terms. Shown in English; a reviewed legal translation is future work.
const PRIVACY = {
  title: 'Privacy notice',
  updated: '7 December 2026',
  sections: [
    ['What we collect', 'Your name, email address, account type, optional country and interface language; your speaking answers while they are scored; the transcript, scores, measurements and feedback of each answer; class memberships and messages you send to teachers; and plan and payment records (card details are handled by PayHere, never by Linguify).'],
    ['Your recordings', 'A recording is used only to produce its transcript and is deleted as soon as the answer has been scored. We keep the transcript and scores so you can review your feedback and progress.'],
    ['How we use it', 'To score your answers, build your practice plan, show your progress to you and to the teachers of classes you join, and to run and improve the service. The scoring uses Google Gemini; transcripts are sent to it for that purpose only.'],
    ['Recruiters', 'Recruiters see a learner only if the learner is an adult and has switched on sharing in Privacy settings. Email addresses are masked. School students are never shown to recruiters. If you add a LinkedIn address or upload a CV, recruiters who can see your profile can open them; you can replace or delete them at any time.'],
    ['Security and administrators', 'Messages, review notes and CVs are encrypted when stored. Administrators run the service but do not read your answers, scores, reports or messages: they see activity such as how many assessments were taken and when. A message becomes visible to an administrator only if someone in the conversation reports it, and every such opening is logged.'],
    ['Your rights', 'Under Sri Lanka’s Personal Data Protection Act No. 9 of 2022 and similar laws elsewhere, you can ask to see, correct or erase your data. Erasure removes your account, scores, sessions, classes and messages from every part of the system; payment records are kept for accounting without your identity.'],
    ['Children', 'School students may use Linguify for learning. Their profiles are never shared with recruiters. Schools that enrol learners under 18 are responsible for obtaining guardian consent.'],
    ['Contact', 'For privacy requests use the Contact page (topic: Privacy and my data). You can also export or delete your data yourself in Settings.'],
  ],
};

const TERMS = {
  title: 'Terms of use',
  updated: '7 December 2026',
  sections: [
    ['How results are assessed', 'Linguify assesses speaking against the published CEFR and IELTS Speaking descriptors for fluency and coherence, vocabulary and grammar, using a method developed and checked with English-language teachers. Any result can be reviewed by a teacher. Pronunciation is assessed separately and shown beside the score. Linguify is independent of the organizations that own and deliver the IELTS test, and its credentials are Linguify credentials, not IELTS or Cambridge certificates.'],
    ['Fair use', 'Answer in your own voice and words. Attempts to manipulate the scoring (for example by instructing the examiner) are detected, flagged and may lead to suspension.'],
    ['Accounts', 'Keep your password private. Teacher and recruiter accounts are approved by an administrator because they can see learner information, and must be used only for teaching or legitimate recruitment.'],
    ['Plans and payments', 'Paid plans are charged in Sri Lankan rupees or US dollars through PayHere. Allowances reset each plan period. During a pilot period allowances may be lifted for everyone. If a payment fails or is cancelled you are not charged.'],
    ['Availability', 'We aim to keep Linguify available but cannot guarantee uninterrupted service. Scores and feedback are provided as guidance, without warranty.'],
  ],
};

export default function LegalPage({ kind }) {
  const doc = kind === 'terms' ? TERMS : PRIVACY;
  return (
    <PublicLayout>
      <article className="container-page max-w-3xl py-16" lang="en">
        <div className="eyebrow">Linguify</div>
        <h1 className="mt-2 text-4xl font-bold text-slate-900">{doc.title}</h1>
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
