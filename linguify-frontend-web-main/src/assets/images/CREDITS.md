# Linguify: image assets and credits

All photographs in the Linguify interface are stored in this folder and listed in `index.js`.

**Source:** [Unsplash](https://unsplash.com)

**Licence:** [Unsplash License](https://unsplash.com/license). The photos may be used for free, for commercial and non-commercial purposes, without asking permission. Attribution is not required, but we credit every photographer below and on the website's **Image credits** page (`/credits`). The licence does not allow selling the photos unaltered, or using them to build a competing photo service.

**Processing:** Each photo was downloaded from its Unsplash page, resized for the web (900 to 1920 px wide), and saved as a progressive JPEG at quality 78 with the camera metadata removed. Nothing else was changed; colour and crop are handled in CSS.

**Downloaded:** 6 December 2026.

The icons are from [Lucide](https://lucide.dev) (ISC licence). The CEFR level graphics and the waveform are drawn in code (`src/components/Illustrations.jsx`).

| File | Used on | Photographer | Unsplash page |
|---|---|---|---|
| `landing/hero-learner.jpg` | Home page, top section | Sanket Mishra | https://unsplash.com/photos/vvE2GOnGudg |
| `landing/step-goal.jpg` | Home page, "How it works" step 1 | Kelum Chathuranga | https://unsplash.com/photos/0m-6I48ChD8 |
| `landing/step-speak.jpg` | Home page, "How it works" step 2 | Javier Contreras | https://unsplash.com/photos/sT_kBDsNT9s |
| `landing/step-report.jpg` | Home page, "How it works" step 3 | Yash Parashar | https://unsplash.com/photos/qMnPOToyQ4c |
| `landing/audience-learners.jpg` | Home page, card for learners | Sidath Vimukthi | https://unsplash.com/photos/VsiziLRgBLw |
| `landing/audience-teachers.jpg` | Home page, card for teachers | Tra Nguyen | https://unsplash.com/photos/TVSRWmnW8Us |
| `landing/audience-recruiters.jpg` | Home page, card for recruiters | Skytech Aviation | https://unsplash.com/photos/7eSLtuTYmbU |
| `landing/survey-lecture-hall.jpg` | Home page, survey results band | Adhitya Sibikumar | https://unsplash.com/photos/2uX_7L_10rM |
| `landing/research-campus.jpg` | Home page, research section | Zoshua Colah | https://unsplash.com/photos/YcIFkgLxRwE |
| `landing/cta-graduate.jpg` | Home page, final call to action | Galuh Hari Setiawan | https://unsplash.com/photos/cwVb-V0e9aE |
| `public/pricing-handshake.jpg` | Pricing page header | Mina Rad | https://unsplash.com/photos/qFSQFSmfZkA |
| `auth/login-student.jpg` | Sign-in page | Noman Khan | https://unsplash.com/photos/V4_wB6EywfE |
| `auth/register-students.jpg` | Registration page | Fotos | https://unsplash.com/photos/Xdh_J4xW1QE |
| `app/banner-learner.jpg` | Learner dashboard banner | Sanket Mishra | https://unsplash.com/photos/5DDXd9V71Fk |
| `app/banner-speaking.jpg` | Speaking test, before you start | Romina Farías | https://unsplash.com/photos/s7Op9UUBsFs |
| `app/banner-goal.jpg` | Goal page banner | Zoshua Colah | https://unsplash.com/photos/VWOCv9DxKWA |
| `app/banner-teacher.jpg` | Teacher portal banner | CIMT Hooghly | https://unsplash.com/photos/I4lLt9g8i3k |
| `app/banner-recruiter.jpg` | Recruiter portal banner | Smartworks Coworking | https://unsplash.com/photos/cW4lLTavU80 |
| `app/banner-admin.jpg` | Admin dashboard banner | Arlington Research | https://unsplash.com/photos/kN_kViDchA0 |
| `app/banner-settings.jpg` | Settings banner | Annie Spratt | https://unsplash.com/photos/dWYU3i-mqEo |
| `app/empty-dashboard.jpg` | Dashboard before the first test | Sanket Mishra | https://unsplash.com/photos/9i2t23J7HnE |
| `app/welcome-guide.jpg` | Welcome guide for first-time users | Zoshua Colah | https://unsplash.com/photos/lSGxQbWeIGo |

## Changing a photo

1. Put the new file in the right folder (`landing/`, `auth/`, `app/` or `public/`). JPEG, about 1400 px wide, under 300 KB.
2. In `index.js`, change the matching `import` line (or give the new file the old file's name).
3. Update `alt`, `focus` (which part stays in view when the photo is cropped, e.g. `'50% 30%'`) and the credit.
4. Rebuild: `npm run build`.

## Changing colours

The brand colours (indigo `brand` and violet `accent`) are set once in `tailwind.config.js`. The dark overlay on photos is `bg-photo-scrim` / `bg-photo-fade` in the same file.
