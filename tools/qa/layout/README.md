# Layout audit (responsive check of every page)

Loads every page for every role (public, learner, teacher, recruiter, admin) at several screen widths in a real
browser and reports any page wider than the screen, with the element that causes it, plus script errors.
Screenshots go to `shots/` (ignored by git).

One-time setup (a separate environment, so the services' environments stay unchanged):

    python -m venv tools\qa\layout\.venv
    tools\qa\layout\.venv\Scripts\python.exe -m pip install playwright
    tools\qa\layout\.venv\Scripts\python.exe -m playwright install chromium

Run (system running at http://127.0.0.1:8080):

    linguify-identity-svc--main\.venv\Scripts\python.exe tools\qa\layout\audit_setup.py setup
    set PYTHONIOENCODING=utf-8
    tools\qa\layout\.venv\Scripts\python.exe tools\qa\layout\audit_layout.py [--lang si] [--widths 360,768,1280] [--shots]
    linguify-identity-svc--main\.venv\Scripts\python.exe tools\qa\layout\audit_setup.py cleanup

Result on 29 Nov 2026: 0 overflowing page views and 0 script errors for 21 pages x 5 widths (360-1920 px) in
English, and at 360, 390, 768 and 1280 px in Sinhala and Tamil.
