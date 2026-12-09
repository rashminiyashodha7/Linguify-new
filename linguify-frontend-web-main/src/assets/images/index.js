/**
 * Linguify image library: every photograph used in the interface, in one place.
 *
 * All photos come from Unsplash (https://unsplash.com) under the Unsplash License
 * (https://unsplash.com/license): free for commercial and non-commercial use, no permission needed.
 * Attribution is not required, but each photographer is credited here, in CREDITS.md and on /credits.
 *
 * To change a picture: put the new file in the matching folder and change the import below.
 * `alt` describes the photo for screen readers; `focus` is the CSS object-position used when the photo is
 * cropped, so the person stays in view on narrow screens.
 */
import heroLearner from './landing/hero-learner.jpg';
import stepGoal from './landing/step-goal.jpg';
import stepSpeak from './landing/step-speak.jpg';
import stepReport from './landing/step-report.jpg';
import audienceLearners from './landing/audience-learners.jpg';
import audienceTeachers from './landing/audience-teachers.jpg';
import audienceRecruiters from './landing/audience-recruiters.jpg';
import surveyHall from './landing/survey-lecture-hall.jpg';
import researchCampus from './landing/research-campus.jpg';
import ctaGraduate from './landing/cta-graduate.jpg';
import loginStudent from './auth/login-student.jpg';
import registerStudents from './auth/register-students.jpg';
import bannerLearner from './app/banner-learner.jpg';
import bannerSpeaking from './app/banner-speaking.jpg';
import bannerGoal from './app/banner-goal.jpg';
import bannerTeacher from './app/banner-teacher.jpg';
import bannerRecruiter from './app/banner-recruiter.jpg';
import bannerAdmin from './app/banner-admin.jpg';
import bannerSettings from './app/banner-settings.jpg';
import emptyDashboard from './app/empty-dashboard.jpg';
import welcomeGuide from './app/welcome-guide.jpg';
import pricingHandshake from './public/pricing-handshake.jpg';

const U = (id) => `https://unsplash.com/photos/${id}`;

export const IMAGES = {
  // Public website
  heroLearner: { src: heroLearner, alt: 'A student with headphones practising on a laptop on a campus bench', focus: '62% 40%', by: 'Sanket Mishra', handle: 'sanketgraphy', url: U('vvE2GOnGudg') },
  stepGoal: { src: stepGoal, alt: 'A young man working on a laptop at a desk', focus: '60% 40%', by: 'Kelum Chathuranga', handle: 'kelumchathu', url: U('0m-6I48ChD8') },
  stepSpeak: { src: stepSpeak, alt: 'A woman wearing headphones speaking into a studio microphone', focus: '50% 35%', by: 'Javier Contreras', handle: 'jaen504', url: U('sT_kBDsNT9s') },
  stepReport: { src: stepReport, alt: 'Two young people talking through results on a laptop', focus: '50% 45%', by: 'Yash Parashar', handle: 'lookforyash', url: U('qMnPOToyQ4c') },
  audienceLearners: { src: audienceLearners, alt: 'A woman smiling while reading a book', focus: '45% 40%', by: 'Sidath Vimukthi', handle: 'sidathkc', url: U('VsiziLRgBLw') },
  audienceTeachers: { src: audienceTeachers, alt: 'A teacher writing on a chalkboard in front of a class', focus: '55% 35%', by: 'Tra Nguyen', handle: 'thutra0803', url: U('TVSRWmnW8Us') },
  audienceRecruiters: { src: audienceRecruiters, alt: 'A professional woman at an office desk with a laptop', focus: '50% 35%', by: 'Skytech Aviation', handle: 'skytechaviation0', url: U('7eSLtuTYmbU') },
  surveyHall: { src: surveyHall, alt: 'Students seated in a university lecture hall', focus: '50% 50%', by: 'Adhitya Sibikumar', handle: 'adhitya_2505', url: U('2uX_7L_10rM') },
  researchCampus: { src: researchCampus, alt: 'A colonial-era red-brick school building in Sri Lanka with students in the yard', focus: '50% 50%', by: 'Zoshua Colah', handle: 'zoshuacolah', url: U('YcIFkgLxRwE') },
  ctaGraduate: { src: ctaGraduate, alt: 'A smiling graduate holding her certificate', focus: '55% 30%', by: 'Galuh Hari Setiawan', handle: 'kosafoto', url: U('cwVb-V0e9aE') },
  pricingHandshake: { src: pricingHandshake, alt: 'Two people shaking hands across a desk', focus: '50% 50%', by: 'Mina Rad', handle: null, url: U('qFSQFSmfZkA') },

  // Sign-in and registration
  loginStudent: { src: loginStudent, alt: 'A young man holding an open laptop', focus: '50% 30%', by: 'Noman Khan', handle: 'nomankhannn', url: U('V4_wB6EywfE') },
  registerStudents: { src: registerStudents, alt: 'Two students with backpacks looking at a book together', focus: '55% 35%', by: 'Fotos', handle: 'fotospk', url: U('Xdh_J4xW1QE') },

  // Signed-in pages
  bannerLearner: { src: bannerLearner, alt: 'A student working on a laptop on a campus bench', focus: '50% 20%', by: 'Sanket Mishra', handle: 'sanketgraphy', url: U('5DDXd9V71Fk') },
  bannerSpeaking: { src: bannerSpeaking, alt: 'A smiling woman beside a microphone', focus: '50% 40%', by: 'Romina Farías', handle: 'rominafa', url: U('s7Op9UUBsFs') },
  bannerGoal: { src: bannerGoal, alt: 'A tree-lined path on a campus in Sri Lanka', focus: '50% 55%', by: 'Zoshua Colah', handle: 'zoshuacolah', url: U('VWOCv9DxKWA') },
  bannerTeacher: { src: bannerTeacher, alt: 'A teacher with her students in a classroom', focus: '70% 45%', by: 'CIMT Hooghly', handle: 'cimthooghly', url: U('I4lLt9g8i3k') },
  bannerRecruiter: { src: bannerRecruiter, alt: 'A team meeting in a modern office', focus: '60% 40%', by: 'Smartworks Coworking', handle: 'smartworkscoworking', url: U('cW4lLTavU80') },
  bannerAdmin: { src: bannerAdmin, alt: 'A bright open-plan office', focus: '50% 50%', by: 'Arlington Research', handle: 'arlington_research', url: U('kN_kViDchA0') },
  bannerSettings: { src: bannerSettings, alt: 'People working on laptops around a table', focus: '50% 50%', by: 'Annie Spratt', handle: 'anniespratt', url: U('dWYU3i-mqEo') },
  emptyDashboard: { src: emptyDashboard, alt: 'A student getting ready to practise on her laptop', focus: '40% 35%', by: 'Sanket Mishra', handle: 'sanketgraphy', url: U('9i2t23J7HnE') },
  welcomeGuide: { src: welcomeGuide, alt: 'Friends watching the sunset over the ocean in Sri Lanka', focus: '50% 55%', by: 'Zoshua Colah', handle: 'zoshuacolah', url: U('lSGxQbWeIGo') },
};

/** The page banner photo for each signed-in area. */
export const BANNERS = {
  learner: IMAGES.bannerLearner,
  speaking: IMAGES.bannerSpeaking,
  goal: IMAGES.bannerGoal,
  teacher: IMAGES.bannerTeacher,
  recruiter: IMAGES.bannerRecruiter,
  admin: IMAGES.bannerAdmin,
  settings: IMAGES.bannerSettings,
};

export const UNSPLASH_LICENSE = 'https://unsplash.com/license';
