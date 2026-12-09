"""Build the catalogue of English-intensive professional roles in Sri Lanka (data/jobs/sl_professional_roles.json).

Why a catalogue: the earlier job list offered every O*NET occupation (894, including plumbing, cleaning and clerical
work), but Linguify's purpose is spoken English for work, so it should suggest the professional roles in which
spoken English decides who is hired and promoted in Sri Lanka: IT and software export, business analysis,
project and product management, banking, marketing and sales, BPO/KPO customer experience, HR and training,
education, tourism and hospitality, healthcare, law, media, aviation and logistics.

How each role's level is set (transparent and reproducible):
  1. Each role is anchored to one O*NET 30.2 occupation (data/onet/occupations.csv). Its Oral Communication
     Demand Index (OCDI, thesis Eq. 3.7) gives the base level of the ASSOCIATE tier:
         OCDI < 53  -> B1,   53 <= OCDI < 59 -> B2,   OCDI >= 59 -> C1
  2. A few roles are adjusted for the Sri Lankan labour market, each with its reason (OVERRIDES below), e.g. voice
     customer support for overseas clients, where employers test spoken English at hiring.
  3. Seniority tiers: trainee = base - 1, associate = base, senior = base + 1, lead/manager = base + 1 with the
     leadership scales (meetings, putting a case) required too. Floor B1 (these are English-intensive roles);
     ceiling C1, or C2 for the few roles whose work is spoken English itself (law, lecturing, broadcasting,
     interpreting, English teaching).
  4. Each role names its key CEFR workplace speaking scales (data/workplace_bank.json), which the fit model uses.

Run from "Linguify new":  python ml/job_matching/build_catalogue.py
"""
import csv
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "jobs", "sl_professional_roles.json")
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
TIERS = [("trainee", "Trainee / Intern", -1), ("associate", "Associate", 0), ("senior", "Senior", 1),
         ("lead", "Lead / Manager", 1)]
LEAD_SCALES = ["meetings", "putting_a_case"]
VERSION = "sl-roles-2026.12"

CATEGORIES = {
    "software_it": "Software & IT",
    "business_analysis": "Business Analysis & Data",
    "project_product": "Project & Product Management",
    "banking_finance": "Banking & Finance",
    "marketing_sales": "Marketing, Sales & Customer Success",
    "bpo_cx": "BPO / KPO & Customer Experience",
    "hr_training": "HR & Corporate Training",
    "education": "Education",
    "hospitality_tourism": "Hospitality & Tourism",
    "healthcare": "Healthcare",
    "law_compliance": "Law & Compliance",
    "media_comms": "Media & Communications",
    "aviation_logistics": "Aviation & Logistics",
}

# id, category, title, O*NET code, key scales, tier titles (trainee, associate, senior, lead), what English is for
ROLES = [
    ("software_engineer", "software_it", "Software Engineer", "15-1252.00", ["information_exchange", "cooperation", "meetings"],
     ["Intern Software Engineer", "Software Engineer", "Senior Software Engineer", "Tech Lead"],
     "Daily stand-ups, requirement clarifications and code reviews with overseas clients and teams."),
    ("qa_engineer", "software_it", "QA Engineer", "15-1253.00", ["information_exchange", "cooperation"],
     ["Trainee QA Engineer", "QA Engineer", "Senior QA Engineer", "QA Lead"],
     "Explaining defects, test results and release risks to developers and clients."),
    ("devops_engineer", "software_it", "DevOps / Cloud Engineer", "15-1244.00", ["information_exchange", "cooperation"],
     ["Trainee DevOps Engineer", "DevOps Engineer", "Senior DevOps Engineer", "DevOps Lead"],
     "Incident calls, change discussions and hand-overs across time zones."),
    ("web_developer", "software_it", "Front-end / Web Developer", "15-1254.00", ["information_exchange", "cooperation"],
     ["Intern Web Developer", "Web Developer", "Senior Web Developer", "Front-end Lead"],
     "Discussing designs and changes with designers, product owners and clients."),
    ("it_support", "software_it", "IT Support Engineer (international)", "15-1232.00", ["information_exchange", "cooperation", "experience"],
     ["IT Support Trainee", "IT Support Engineer", "Senior Support Engineer", "Support Team Lead"],
     "Remote support calls with users abroad: understanding a problem and talking them through the fix."),
    ("security_analyst", "software_it", "Cyber Security Analyst", "15-1212.00", ["information_exchange", "putting_a_case"],
     ["Security Intern", "Security Analyst", "Senior Security Analyst", "Security Lead"],
     "Explaining risks and incidents to technical and non-technical stakeholders."),
    ("solutions_architect", "software_it", "Solutions Architect", "15-1299.08", ["putting_a_case", "meetings", "information_exchange"],
     ["Associate Architect", "Solutions Architect", "Senior Solutions Architect", "Principal Architect"],
     "Presenting and defending technical designs to clients and pre-sales meetings."),
    ("ux_designer", "software_it", "UI/UX Designer", "27-1024.00", ["information_exchange", "putting_a_case", "cooperation"],
     ["UX Intern", "UI/UX Designer", "Senior UX Designer", "Design Lead"],
     "User-research interviews and design presentations to clients."),
    ("technical_writer", "software_it", "Technical Writer", "27-3042.00", ["information_exchange", "cooperation"],
     ["Trainee Technical Writer", "Technical Writer", "Senior Technical Writer", "Documentation Lead"],
     "Interviewing engineers and subject experts to document products."),

    ("business_analyst", "business_analysis", "Business Analyst", "15-1211.00", ["meetings", "information_exchange", "putting_a_case"],
     ["Trainee Business Analyst", "Business Analyst", "Senior Business Analyst", "Lead Business Analyst"],
     "Running requirement workshops, clarifying needs with clients and presenting solutions."),
    ("data_analyst", "business_analysis", "Data / BI Analyst", "15-2051.01", ["information_exchange", "putting_a_case"],
     ["Trainee Data Analyst", "Data Analyst", "Senior Data Analyst", "Analytics Lead"],
     "Explaining findings and dashboards to managers and clients."),
    ("management_consultant", "business_analysis", "Management Consultant", "13-1111.00", ["putting_a_case", "meetings", "experience"],
     ["Consulting Analyst", "Consultant", "Senior Consultant", "Engagement Manager"],
     "Client interviews, workshops and recommendations to senior management."),
    ("kpo_research_analyst", "business_analysis", "KPO Research Analyst", "13-1161.00", ["information_exchange", "experience"],
     ["Research Trainee", "Research Analyst", "Senior Research Analyst", "Research Team Lead"],
     "Calls with overseas analysts and clients about research findings."),

    ("project_manager", "project_product", "IT Project Manager", "15-1299.09", ["meetings", "putting_a_case", "cooperation"],
     ["Project Coordinator", "Project Manager", "Senior Project Manager", "Programme Manager"],
     "Status meetings, scope negotiation and reporting to clients and leadership."),
    ("scrum_master", "project_product", "Scrum Master", "15-1299.09", ["meetings", "cooperation", "putting_a_case"],
     ["Associate Scrum Master", "Scrum Master", "Senior Scrum Master", "Agile Coach"],
     "Facilitating ceremonies and resolving blockers with distributed teams."),
    ("product_manager", "project_product", "Product Manager", "15-1299.09", ["putting_a_case", "meetings", "information_exchange"],
     ["Associate Product Manager", "Product Manager", "Senior Product Manager", "Head of Product"],
     "Presenting road maps and negotiating priorities with customers and leadership."),

    ("relationship_manager", "banking_finance", "Relationship Manager", "41-3031.00", ["putting_a_case", "information_exchange", "experience"],
     ["Relationship Officer", "Relationship Manager", "Senior Relationship Manager", "Head of Relationship Banking"],
     "Advising corporate and private-banking clients, often in English."),
    ("financial_analyst", "banking_finance", "Credit / Financial Analyst", "13-2041.00", ["information_exchange", "putting_a_case"],
     ["Trainee Analyst", "Financial Analyst", "Senior Financial Analyst", "Finance Manager"],
     "Presenting analyses and recommendations to credit committees and management."),
    ("investment_advisor", "banking_finance", "Investment / Wealth Advisor", "13-2052.00", ["putting_a_case", "information_exchange"],
     ["Trainee Advisor", "Investment Advisor", "Senior Advisor", "Wealth Manager"],
     "Explaining products and risk to clients and earning their trust."),
    ("auditor", "banking_finance", "External Auditor", "13-2011.00", ["information_exchange", "meetings"],
     ["Audit Trainee", "Audit Associate", "Audit Senior", "Audit Manager"],
     "Client meetings, interviews with finance teams and presenting findings."),

    ("digital_marketer", "marketing_sales", "Digital Marketing Executive", "13-1161.01", ["putting_a_case", "cooperation"],
     ["Digital Marketing Intern", "Digital Marketing Executive", "Senior Digital Marketer", "Digital Marketing Manager"],
     "Pitching campaigns and reporting results to clients and brand teams."),
    ("brand_manager", "marketing_sales", "Brand Manager", "11-2021.00", ["putting_a_case", "meetings", "cooperation"],
     ["Management Trainee (Marketing)", "Assistant Brand Manager", "Brand Manager", "Marketing Manager"],
     "Presenting brand plans, briefing agencies and leading cross-functional meetings."),
    ("business_development", "marketing_sales", "Business Development Executive", "41-4011.00", ["putting_a_case", "information_exchange", "experience"],
     ["BD Trainee", "Business Development Executive", "Senior BD Manager", "Head of Business Development"],
     "Pitching services to overseas prospects and negotiating deals."),
    ("account_manager", "marketing_sales", "Key Account Manager", "41-4012.00", ["putting_a_case", "information_exchange", "meetings"],
     ["Account Executive Trainee", "Account Manager", "Senior Account Manager", "Head of Accounts"],
     "Keeping client relationships, reviews and renewals."),
    ("customer_success", "marketing_sales", "Customer Success Manager", "43-4051.00", ["information_exchange", "putting_a_case", "cooperation"],
     ["Customer Success Associate", "Customer Success Manager", "Senior CSM", "Head of Customer Success"],
     "Onboarding and advising overseas SaaS customers on video calls."),

    ("cx_voice", "bpo_cx", "Customer Experience Associate (voice)", "43-4051.00", ["information_exchange", "cooperation"],
     ["CX Trainee", "Customer Experience Associate", "Senior CX Associate", "CX Team Leader"],
     "Voice support for customers in the UK, US and Australia."),
    ("cx_quality", "bpo_cx", "CX Quality & Training Analyst", "13-1151.00", ["information_exchange", "putting_a_case", "meetings"],
     ["Quality Trainee", "Quality Analyst", "Senior Quality Analyst", "Quality & Training Manager"],
     "Evaluating calls and coaching agents on how they speak to customers."),
    ("bpo_operations", "bpo_cx", "BPO Operations Manager", "43-1011.00", ["meetings", "putting_a_case", "cooperation"],
     ["Operations Trainee", "Assistant Operations Manager", "Operations Manager", "Senior Operations Manager"],
     "Client governance calls, team briefings and escalations."),

    ("hr_executive", "hr_training", "HR Executive", "13-1071.00", ["information_exchange", "cooperation", "putting_a_case"],
     ["HR Trainee", "HR Executive", "Senior HR Executive", "HR Manager"],
     "Employee conversations, policy briefings and handling grievances."),
    ("talent_acquisition", "hr_training", "Talent Acquisition Specialist", "13-1071.00", ["information_exchange", "putting_a_case", "experience"],
     ["Recruitment Trainee", "Talent Acquisition Specialist", "Senior Recruiter", "Talent Acquisition Lead"],
     "Interviewing candidates and selling roles to them."),
    ("ld_specialist", "hr_training", "Learning & Development Specialist", "13-1151.00", ["information_exchange", "meetings", "putting_a_case"],
     ["L&D Trainee", "L&D Specialist", "Senior L&D Specialist", "L&D Manager"],
     "Running workshops and training sessions for staff."),
    ("hr_business_partner", "hr_training", "HR Business Partner", "11-3121.00", ["putting_a_case", "meetings", "cooperation"],
     ["HR Associate", "HR Business Partner", "Senior HR Business Partner", "Head of HR"],
     "Advising managers and leading difficult conversations."),

    ("english_teacher", "education", "English Teacher", "25-2031.00", ["information_exchange", "putting_a_case", "meetings"],
     ["Trainee Teacher", "English Teacher", "Senior English Teacher", "Head of English"],
     "Teaching through English and modelling spoken English for students."),
    ("spoken_english_trainer", "education", "Spoken English / IELTS Trainer", "25-3011.00", ["information_exchange", "putting_a_case"],
     ["Assistant Trainer", "Spoken English Trainer", "Senior Trainer", "Academic Coordinator"],
     "Teaching speaking itself: explanation, feedback and fluent model speech."),
    ("lecturer", "education", "University Lecturer", "25-1123.00", ["putting_a_case", "information_exchange", "meetings"],
     ["Assistant Lecturer", "Lecturer", "Senior Lecturer", "Professor / Head of Department"],
     "Lectures, supervision and academic discussion in English."),
    ("corporate_trainer", "education", "Corporate Trainer", "13-1151.00", ["information_exchange", "putting_a_case", "meetings"],
     ["Associate Trainer", "Corporate Trainer", "Senior Corporate Trainer", "Training Manager"],
     "Delivering soft-skills and product training to adult professionals."),

    ("guest_relations", "hospitality_tourism", "Guest Relations Executive", "43-4081.00", ["information_exchange", "cooperation", "experience"],
     ["Guest Relations Trainee", "Guest Relations Executive", "Senior Guest Relations Executive", "Front Office Manager"],
     "Welcoming international guests, handling requests and complaints."),
    ("travel_consultant", "hospitality_tourism", "Travel Consultant", "41-3041.00", ["information_exchange", "putting_a_case"],
     ["Travel Trainee", "Travel Consultant", "Senior Travel Consultant", "Travel Operations Manager"],
     "Planning tours with overseas clients and agents by phone and video."),
    ("tourist_guide", "hospitality_tourism", "National Tourist Guide", "39-7011.00", ["information_exchange", "experience"],
     ["Trainee Guide", "National Tourist Guide", "Senior Guide", "Tour Manager"],
     "Explaining history, culture and nature to foreign visitors for hours at a time."),
    ("hotel_manager", "hospitality_tourism", "Hotel Operations Manager", "11-9081.00", ["meetings", "putting_a_case", "cooperation"],
     ["Hotel Management Trainee", "Assistant Manager", "Operations Manager", "General Manager"],
     "Guest recovery, staff briefings and meetings with tour operators."),
    ("event_coordinator", "hospitality_tourism", "Event & MICE Coordinator", "13-1121.00", ["information_exchange", "cooperation", "meetings"],
     ["Events Trainee", "Event Coordinator", "Senior Event Manager", "Head of Events"],
     "Coordinating conferences and weddings with overseas clients and suppliers."),

    ("nurse", "healthcare", "Nurse (private / international)", "29-1141.00", ["information_exchange", "cooperation"],
     ["Student Nurse", "Staff Nurse", "Senior Nurse", "Nursing Manager"],
     "Talking with patients and doctors; overseas registration tests spoken English."),
    ("pharmacist", "healthcare", "Pharmacist", "29-1051.00", ["information_exchange", "cooperation"],
     ["Pre-registration Pharmacist", "Pharmacist", "Senior Pharmacist", "Chief Pharmacist"],
     "Counselling patients and advising prescribers."),
    ("medical_representative", "healthcare", "Medical Representative", "41-4012.00", ["putting_a_case", "information_exchange"],
     ["Trainee Medical Representative", "Medical Representative", "Senior Medical Representative", "Area Sales Manager"],
     "Presenting products to doctors and pharmacists."),
    ("healthcare_admin", "healthcare", "Healthcare Administrator", "11-9111.00", ["meetings", "putting_a_case", "cooperation"],
     ["Administration Trainee", "Healthcare Administrator", "Senior Administrator", "Hospital Manager"],
     "Coordinating departments, patients and international insurers."),

    ("lawyer", "law_compliance", "Attorney-at-Law (corporate)", "23-1011.00", ["putting_a_case", "information_exchange", "meetings"],
     ["Apprentice / Legal Intern", "Associate", "Senior Associate", "Partner"],
     "Advising clients, negotiating and arguing in English."),
    ("legal_officer", "law_compliance", "Legal Officer (in-house)", "23-2011.00", ["information_exchange", "putting_a_case"],
     ["Legal Trainee", "Legal Officer", "Senior Legal Officer", "Legal Manager"],
     "Explaining contracts and legal risk to business teams."),
    ("compliance_officer", "law_compliance", "Compliance / AML Officer", "13-1041.00", ["information_exchange", "putting_a_case"],
     ["Compliance Trainee", "Compliance Officer", "Senior Compliance Officer", "Head of Compliance"],
     "Interviews, investigations and briefings to management and regulators."),

    ("pr_executive", "media_comms", "PR / Corporate Communications Executive", "27-3031.00", ["putting_a_case", "information_exchange", "meetings"],
     ["Communications Trainee", "PR Executive", "Senior PR Executive", "Head of Communications"],
     "Media briefings, client meetings and speaking for the organisation."),
    ("journalist", "media_comms", "Journalist (English media)", "27-3023.00", ["information_exchange", "experience"],
     ["Trainee Journalist", "Journalist", "Senior Journalist", "News Editor"],
     "Interviews, reporting and editorial meetings in English."),
    ("presenter", "media_comms", "TV / Radio Presenter (English)", "27-3011.00", ["information_exchange", "experience", "putting_a_case"],
     ["Trainee Presenter", "Presenter", "Senior Presenter", "Head of Programming"],
     "Live presenting and interviewing in English."),
    ("interpreter", "media_comms", "Interpreter / Translator", "27-3091.00", ["information_exchange"],
     ["Trainee Interpreter", "Interpreter", "Senior Interpreter", "Lead Interpreter"],
     "Interpreting meetings, courts and conferences."),
    ("content_writer", "media_comms", "Content Writer / Copywriter", "27-3043.00", ["information_exchange", "cooperation"],
     ["Content Intern", "Content Writer", "Senior Copywriter", "Content Lead"],
     "Client briefings and presenting ideas to brand teams."),

    ("cabin_crew", "aviation_logistics", "Cabin Crew", "53-2031.00", ["information_exchange", "cooperation"],
     ["Cabin Crew Trainee", "Cabin Crew", "Senior Cabin Crew", "Cabin Supervisor"],
     "Safety briefings and service for international passengers."),
    ("airline_customer_service", "aviation_logistics", "Airline / Airport Customer Service Agent", "43-4181.00", ["information_exchange", "cooperation"],
     ["Customer Service Trainee", "Customer Service Agent", "Senior Agent", "Duty Manager"],
     "Check-in, transfers and disruption handling with international travellers."),
    ("logistics_coordinator", "aviation_logistics", "Logistics / Freight Coordinator", "13-1081.00", ["information_exchange", "cooperation", "meetings"],
     ["Logistics Trainee", "Logistics Executive", "Senior Logistics Executive", "Logistics Manager"],
     "Coordinating shipments with overseas agents, shipping lines and clients."),
]

# Sri Lankan labour-market adjustments of the associate level (O*NET describes the US labour market)
OVERRIDES = {
    "cx_voice": ("B2", "Voice support for overseas customers: Sri Lankan BPOs test spoken English at hiring."),
    "customer_success": ("B2", "Advises overseas SaaS customers on video calls; employers expect upper-intermediate speaking."),
    "ux_designer": ("B2", "User-research interviews and design presentations to clients."),
    "guest_relations": ("B2", "Speaks with international guests all day, including complaint handling."),
    "tourist_guide": ("B2", "Licensed national guides explain history and culture to foreign groups for hours."),
    "project_manager": ("C1", "Negotiates scope and reports to overseas clients and leadership; O*NET's own required level is C1."),
    "product_manager": ("C1", "Presents road maps and negotiates priorities with customers and leadership."),
    "spoken_english_trainer": ("C1", "Teaches speaking itself, so fluent model speech is part of the job."),
    "medical_representative": ("B2", "Short product presentations to doctors; most Sri Lankan employers ask for good spoken English, not advanced."),
}
C2_ROLES = {"lawyer", "lecturer", "presenter", "interpreter", "english_teacher", "spoken_english_trainer"}


def base_from_ocdi(ocdi):
    return "B1" if ocdi < 53 else "B2" if ocdi < 59 else "C1"


def main():
    onet = {r["onet_soc_code"]: r for r in csv.DictReader(open(os.path.join(ROOT, "data", "onet", "occupations.csv"),
                                                              encoding="utf-8"))}
    roles = []
    for rid, cat, title, code, scales, tier_titles, use in ROLES:
        o = onet[code]
        ocdi = float(o["ocdi"])
        base, basis = base_from_ocdi(ocdi), f"O*NET OCDI {ocdi:.1f} -> {base_from_ocdi(ocdi)}"
        if rid in OVERRIDES:
            base, why = OVERRIDES[rid]
            basis += f"; adjusted to {base} for Sri Lanka: {why}"
        cap = 5 if rid in C2_ROLES else 4  # index of C2 / C1
        tiers = []
        for (tid, tname, offset), ttitle in zip(TIERS, tier_titles):
            idx = max(2, min(cap, LEVELS.index(base) + offset))
            scales_needed = list(dict.fromkeys(scales + (LEAD_SCALES if tid == "lead" else [])))
            tiers.append({"id": tid, "name": tname, "title": ttitle, "level": LEVELS[idx], "scales": scales_needed})
        roles.append({"id": rid, "title": title, "category": cat, "category_name": CATEGORIES[cat],
                      "onet_code": code, "onet_occupation": o["occupation"], "ocdi": ocdi, "job_zone": o["job_zone"],
                      "base_level": base, "basis": basis, "scales": scales, "english_use": use, "tiers": tiers})
    out = {"version": VERSION,
           "about": "English-intensive professional roles in Sri Lanka with the spoken-English level each seniority "
                    "tier needs. Built by ml/job_matching/build_catalogue.py from O*NET 30.2 (CC BY 4.0); see that "
                    "file for the rules and the Sri Lankan adjustments.",
           "level_rule": "associate level from O*NET OCDI: < 53 B1, 53-59 B2, >= 59 C1; trainee -1, senior +1, "
                         "lead +1 with meetings and putting-a-case; floor B1; ceiling C1 (C2 for roles whose work "
                         "is spoken English itself)",
           "categories": [{"id": k, "name": v} for k, v in CATEGORIES.items()],
           "roles": roles}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    levels = {}
    for r in roles:
        for t in r["tiers"]:
            levels[t["level"]] = levels.get(t["level"], 0) + 1
    print(f"{len(roles)} roles in {len(CATEGORIES)} categories, {len(roles) * 4} role-tiers; tier levels {levels}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
