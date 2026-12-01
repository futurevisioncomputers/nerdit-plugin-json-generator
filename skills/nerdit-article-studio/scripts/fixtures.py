"""A brief, research and article that pass every rule; tests copy and break one thing each."""
import copy

COURSE_URL = "https://nerdit.in/course/adv-excel/preview"

BRIEF = {
    "slot": {"at": "2026-12-02T04:30:00.000Z", "look": "B", "lookName": "Soft cards"},
    "topic": {"courseId": "c1", "kind": "salary and skills guide", "category": "Salary guide"},
    "course": {
        "id": "c1", "slug": "adv-excel", "title": "Advanced Microsoft Excel: Data Analysis",
        "description": "Clean, analyse and automate data in Excel.", "difficulty": "Intermediate", "duration": "12 hours",
        "learningOutcomes": ["Clean data with Power Query"],
        "lessonTitles": ["Power Query basics", "PivotTables in practice", "Automation with VBA"],
        "url": COURSE_URL,
    },
    "keyword": "Advanced Microsoft Excel",
    "kinds": ["how-to guide", "beginner explainer", "course spotlight", "salary and skills guide", "career roadmap"],
    "autoWrite": True,
}

RESEARCH = [
    {"url": "https://www.naukri.com/data-analyst-jobs", "quote": "Data analyst salaries range from ₹4 lakh to ₹9 lakh per year."},
    {"url": "https://www.ambitionbox.com/mis-executive-salary", "quote": "MIS executives earn ₹3.5 lakh a year on average."},
    {"url": "https://www.indeed.com/career/mis-executive/salaries", "quote": "MIS executive roles pay ₹3–6 lakh in most cities."},
]

FILLER = ("Practice on a real sheet each evening and write down what changed. "
          "Small daily habits beat a long weekend session because the steps stay fresh in your hands. ")

PAY_ANCHOR = "Data analyst roles pay ₹4–9 lakh, and MIS executive roles pay ₹3–6 lakh."
SKILL_ANCHOR = "Learn Power Query first, then PivotTables, then VBA."


def _markdown() -> str:
    para = (FILLER * 6).strip()
    return "\n\n".join([
        "Advanced Microsoft Excel skills still open doors for freshers in India. This guide shows the pay, the skills and "
        f"the first steps, with links to the [free course]({COURSE_URL}).",
        "## Pay by role",
        PAY_ANCHOR,
        "MIS executives earn ₹3.5 lakh a year on average when they start.",
        para,
        "## Skills to learn",
        SKILL_ANCHOR,
        para,
        "## Where the jobs are",
        para,
        "## How to prepare",
        f"Start with the [course page]({COURSE_URL}) and keep notes on the [NerdIT blog](https://nerdit.in/blog).",
        para,
        "## Next steps",
        f"Browse [all courses](https://nerdit.in/courses) when you finish. {para}",
        "## Sources",
        "- [Naukri data analyst jobs](https://www.naukri.com/data-analyst-jobs)",
        "- [AmbitionBox MIS executive salary](https://www.ambitionbox.com/mis-executive-salary)",
    ])


ARTICLE = {
    "title": "Advanced Microsoft Excel Salary Guide for India: Pay, Skills and Roles",
    "description": "What Advanced Microsoft Excel skills pay in India, which roles hire for them, and the skills to learn first, "
                   "with sources.",
    "tags": ["Excel", "Salary guide", "Data analysis"],
    "markdown": _markdown(),
    "pictures": [
        {"type": "ranges", "title": "Pay by role", "unit": "lakh", "anchor": PAY_ANCHOR,
         "items": [{"label": "Data analyst", "low": 4, "high": 9}, {"label": "MIS executive", "low": 3, "high": 6}],
         "alt": "Pay ranges for two Excel roles", "caption": "Yearly pay ranges from the sources."},
        {"type": "steps", "title": "Skills to learn", "anchor": SKILL_ANCHOR,
         "steps": ["Power Query", "PivotTables", "VBA"], "alt": "Three skills in order", "caption": "Learn them in this order."},
    ],
}


def article(**over):
    a = copy.deepcopy(ARTICLE)
    a.update(over)
    return a


def brief(**over):
    b = copy.deepcopy(BRIEF)
    b.update(over)
    return b
