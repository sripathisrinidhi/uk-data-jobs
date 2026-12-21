"""Label the eval set in the browser instead of the terminal.

    streamlit run dashboard/label_app.py

Reads and writes eval/labels.csv (same file as `python -m jobsintel.evaluate label`).
Shows the advert and keyword hints only, never the LLM output, so the labels stay unbiased.
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # evaluate.py uses paths relative to the repo root (eval/labels.csv)

from jobsintel import evaluate as ev  # noqa: E402
from jobsintel.config import Settings  # noqa: E402

st.set_page_config(page_title="Label eval jobs", page_icon="🏷️", layout="wide")

LABEL_KEYS = ["seniority", "work_mode", "visa_sponsorship", "role_family"]
NICE = {"seniority": "Seniority", "work_mode": "Work mode",
        "visa_sponsorship": "Visa sponsorship", "role_family": "Role type"}


TECH_TERMS = ["Python", "SQL", "R", "AWS", "Azure", "GCP", "Excel", "Power BI", "Tableau", "Spark",
              "Databricks", "Snowflake", "dbt", "Airflow", "Kafka", "Docker", "Kubernetes", "Terraform",
              "Java", "Scala", "C#", "JavaScript", "TypeScript", "Go", "pandas", "PyTorch", "TensorFlow",
              "scikit-learn", "Machine Learning", "LLMs", "Git", "Linux", "Looker", "BigQuery",
              "CI/CD", "APIs", "Statistics", "MLOps", "MLflow", "LangGraph", "LangChain", "NumPy",
              "DAX", "Computer Vision", "NLP", "Deep Learning", "RAG", "Generative AI", "Hugging Face",
              "PostgreSQL", "MySQL", "SageMaker", "Redshift", "A/B Testing", "Jenkins", "GitHub Actions"]
TERM_PATTERNS = {"R": r"python\s*(?:,|/|and|or)\s*r(?![\w&])|(?<![\w])r\s*(?:,|/|and|or)\s*python|r programming|rstudio",
                 "Go": r"golang|(?<![\w])go (?:programming|language|developer)",
                 "CI/CD": r"ci\s*/\s*cd|continuous integration", "APIs": r"(?<![\w])apis?(?![\w])",
                 "Statistics": r"statistic", "LLMs": r"(?<![\w])llms?(?![\w])|large language model",
                 "Generative AI": r"generative ai|gen ?ai", "Machine Learning": r"machine learning",
                 "Deep Learning": r"deep learning", "Computer Vision": r"computer vision",
                 "A/B Testing": r"a/b test", "Hugging Face": r"hugging ?face"}


def tech_in_advert(text: str) -> list[str]:
    d = (text or "").lower()
    return [s for s in TECH_TERMS
            if re.search(TERM_PATTERNS.get(s, rf"(?<![\w#+]){re.escape(s.lower())}(?![\w#+])"), d)]
TITLE_ROLE = [(r"data engineer", "data_engineer"), (r"data scientist", "data_scientist"),
              (r"\b(?:ml|machine learning|mlops)\b", "ml_engineer"), (r"\bai\b", "ai_engineer"),
              (r"analytics engineer", "analytics_engineer"), (r"analyst", "data_analyst")]


SENIORITY_RULES = ("**Seniority rulebook** (same rules as the LLM prompt): "
                   "1) the title/advert names this role's level: Intern/Internship/Placement → intern; "
                   "Trainee/Graduate/Apprentice/Junior → junior; Head of/Director/VP/people Manager → manager; "
                   "Lead/Principal/Staff → lead; Senior → senior. "
                   "2) no level named → minimum years: 0–1 junior, 2–4 mid, 5+ senior. "
                   "3) otherwise unknown (\"experienced\" alone is not a level).")
YEARS_RE = r"\b(\d{1,2})\s*\+?\s*(?:-|to)?\s*\d*\s*years?['’]?\s*(?:of\s+)?(?:[\w/-]+\s+){0,4}experience"


def seniority_rule(title: str, text: str) -> tuple[str, str] | None:
    """What the rulebook says, from the title first, then the years. None = can't tell by keywords."""
    t = title.lower()
    for pat, level in [(r"\b(intern|internship|placement)\b", "intern"),
                       (r"\b(trainee|graduate|apprentice|junior|entry[- ]level)\b", "junior"),
                       (r"\b(head of|director|vp|vice president)\b", "manager"),
                       (r"\b(lead|principal|staff)\b", "lead"),
                       (r"\b(senior|sr\.?)\b", "senior")]:
        if re.search(pat, t):
            return level, f"title says “{re.search(pat, t).group(0)}”"
    if re.search(r"\bmanager\b", t):
        return None  # people manager or product/project manager: needs reading
    m = re.search(YEARS_RE, (text or "").lower())
    if m and int(m.group(1)) <= 15:
        y = int(m.group(1))
        return ("junior" if y <= 1 else "mid" if y <= 4 else "senior"), f"advert asks for {y}+ years"
    return None


def sanity_warnings(title: str, text: str, skills: str, answers: dict) -> list[str]:
    """Answers that disagree with obvious words in the title or advert. Keyword checks only."""
    t, d, warn = title.lower(), (text or "").lower(), []
    sen = answers.get("seniority")
    expect = seniority_rule(title, text)
    if sen and expect and sen != expect[0]:
        warn.append(f"Seniority is `{sen}`, but the rulebook gives `{expect[0]}` ({expect[1]}).")
    if answers.get("role_family") == "other":
        hit = next((fam for pat, fam in TITLE_ROLE if re.search(pat, t)), None)
        if hit:
            warn.append(f"Role is `other`, but the title looks like `{hit}`.")
    if answers.get("visa_sponsorship") == "yes" and not re.search(r"sponsor|visa", d):
        warn.append("Visa is `yes`, but the advert never says *sponsor* or *visa*. Usually that means `unknown`.")
    if answers.get("visa_sponsorship") == "no" and not re.search(r"sponsor|visa|right to work", d):
        warn.append("Visa is `no`, but the advert doesn't mention sponsorship or right to work.")
    wm = answers.get("work_mode")
    if wm == "onsite" and re.search(r"remote|work from home|wfh|hybrid", t + " " + d):
        warn.append("Work mode is `onsite`, but the advert mentions remote / hybrid / work from home.")
    if wm == "onsite" and not re.search(r"on-?site|in the office|office[- ]based|on site|based (?:at|in) (?:our|the)|"
                                        r"days? (?:a|per) week|workshop|factory|plant|lab\b", t + " " + d):
        warn.append("Work mode is `onsite`, but the advert never says office / on-site. If it isn't stated, use `unknown`.")
    if wm == "unknown":
        said = re.findall(r"hybrid|fully remote|remote|work from home|wfh|on-?site|office[- ]based|"
                          r"\d days? (?:a|per) week in", t + " " + d)
        if said:
            warn.append(f"Work mode is `unknown`, but the advert says: {', '.join(sorted(set(said)))}.")
    if wm in {"remote", "hybrid"} and not re.search(r"remote|work from home|wfh|hybrid|days? (?:a|per) week", t + " " + d):
        warn.append(f"Work mode is `{wm}`, but the advert doesn't mention remote or hybrid working.")
    if (answers.get("_years") or "none") == "none":
        m = re.search(r"\b(\d{1,2})\s*\+?\s*(?:-|to)?\s*\d*\s*years?['’]?\s*(?:of\s+)?(?:[\w/-]+\s+){0,4}experience", d)
        if m and int(m.group(1)) <= 15:  # "50 years' experience" is about the company, not the candidate
            warn.append(f"Years is empty, but the advert says: “{m.group(0)}”.")
    have = {x.lower() for x in ev.split_skills(skills)} if skills.strip() else set()
    missing = [s for s in tech_in_advert(text) if s.lower() not in have]
    if missing and (not have or len(missing) >= 1):
        lead = "Skills is empty" if not have else "Your skills label is missing some"
        warn.append(f"{lead}: the advert mentions " + ", ".join(missing[:12]) + ". Add the ones it asks for.")
    return warn


def read_rows() -> list[dict]:
    with ev.LABELS.open() as f:
        return list(csv.DictReader(f))


def is_done(row: dict) -> bool:
    return bool((row.get("seniority") or "").strip())


@st.cache_data(show_spinner="Loading the 50 adverts from the database...")
def load_jobs(ids: tuple[int, ...]) -> dict[int, dict]:
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(Settings().database_url) as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, title, company, location, url, description FROM jobs WHERE id = ANY(%s)",
                    (list(ids),))
        return {j["id"]: j for j in cur.fetchall()}


# ---------------- checks ----------------

if not ev.LABELS.exists():
    st.error("eval/labels.csv not found. Run first: `python -m jobsintel.evaluate sample --n 50`")
    st.stop()
if not Settings().database_url:
    st.error("DATABASE_URL is not set. Add it to .env in the project folder.")
    st.stop()

rows = read_rows()
jobs = load_jobs(tuple(int(r["job_id"]) for r in rows))
n_done = sum(is_done(r) for r in rows)


def row_warnings(r: dict) -> list[str]:
    if not is_done(r):
        return []
    j = jobs.get(int(r["job_id"]), {})
    return sanity_warnings(j.get("title", r["title"]), j.get("description", ""), r.get("skills", ""),
                           {**{k: (r.get(k) or "").strip().lower() for k in LABEL_KEYS},
                            "_years": (r.get("experience_years_min") or "").strip().lower() or "none"})


flagged = [k for k, r in enumerate(rows) if row_warnings(r)]

if "i" not in st.session_state:
    st.session_state.i = next((k for k, r in enumerate(rows) if not is_done(r)), 0)

# ---------------- sidebar ----------------

with st.sidebar:
    st.header("🏷️ Eval labelling")
    st.progress(n_done / len(rows), text=f"{n_done} / {len(rows)} labelled")
    choice = st.selectbox(
        "Go to job", range(len(rows)), index=st.session_state.i,
        format_func=lambda k: (f"{'⚠️' if k in flagged else '✅' if is_done(rows[k]) else '⬜'} "
                               f"{k + 1}. {rows[k]['title'][:40]}"))
    if choice != st.session_state.i:
        st.session_state.i = choice
        st.rerun()
    if st.button("Next unlabelled ➜", use_container_width=True, disabled=n_done == len(rows)):
        st.session_state.i = next(k for k, r in enumerate(rows) if not is_done(r))
        st.rerun()

    if flagged:
        st.warning(f"⚠️ {len(flagged)} saved labels disagree with their advert. Please re-check them.")
        if st.button("Next ⚠️ to re-check", use_container_width=True):
            st.session_state.i = next((k for k in flagged if k > st.session_state.i), flagged[0])
            st.rerun()

    st.divider()
    st.caption("When all jobs are labelled, score the LLM against your labels.")
    if st.button("📏 Run score", use_container_width=True, disabled=n_done < len(rows), type="primary"):
        with st.spinner("Scoring (may call Gemini for jobs not yet enriched)..."):
            code = ev.main(["score"])
        if code == 0:
            st.session_state.show_report = True
        else:
            st.error("Score failed. Check the terminal where streamlit is running for the reason.")

if st.session_state.get("show_report") and ev.REPORT.exists():
    st.success("Report saved to eval/report.md")
    st.markdown(ev.REPORT.read_text())
    if st.button("⬅ Back to labelling"):
        st.session_state.show_report = False
        st.rerun()
    st.stop()

# ---------------- one job ----------------

i = st.session_state.i
row = rows[i]
job = jobs.get(int(row["job_id"]), {})

st.subheader(f"{i + 1}. {job.get('title', row['title'])}")
st.caption(f"{job.get('company', row['company'])} · {job.get('location', '')} · job_id {row['job_id']}"
           + (f" · [open advert]({job['url']})" if job.get("url") else ""))
if is_done(row):
    st.info("Already labelled. Saving will overwrite these answers.")
    for w in row_warnings(row):
        st.warning(w)

left, right = st.columns([3, 2], gap="large")

with left:
    st.markdown("**Advert**")
    with st.container(height=520):
        st.write(job.get("description", "(description not found in the database)"))

with right:
    st.markdown("**Hints** (sentences from the advert that matter; nothing found = probably unknown)")
    for kind, lines in ev.find_hints(job.get("description", "")).items():
        st.markdown(f"*{kind.title()}*")
        st.caption("\n\n".join(f"• {l}" for l in lines) if lines else "(not mentioned)")

    with st.form(f"label_{row['job_id']}", clear_on_submit=False):
        skills = st.text_input("1) Technical skills, separated by ;", value=row.get("skills", ""),
                               placeholder="Python; SQL; AWS  (leave empty if none)")
        prev_years = row.get("experience_years_min", "")
        years = st.text_input("2) Minimum years of experience", value="" if prev_years == "none" else prev_years,
                              placeholder="number, or empty if not stated")
        answers = {}
        for key in LABEL_KEYS:
            opts = ev.ALLOWED[key]
            cur = (row.get(key) or "").strip().lower()
            answers[key] = st.radio(f"{3 + LABEL_KEYS.index(key)}) {NICE[key]}", opts, horizontal=True,
                                    index=opts.index(cur) if cur in opts else None, key=f"{key}_{row['job_id']}")
            if key == "seniority":
                st.caption(SENIORITY_RULES)
        notes = st.text_input("Notes (optional)", value=row.get("notes", ""))
        submitted = st.form_submit_button("💾 Save & next", type="primary", use_container_width=True)

    if submitted:
        problems = []
        if re.fullmatch(r"\d+", skills.strip()):
            problems.append("Skills looks like a number. Type skill names, or leave it empty.")
        if years.strip() and not re.search(r"\d", years):
            problems.append("Years must be a number, or empty if not stated.")
        problems += [f"Choose a value for {NICE[k]}." for k, v in answers.items() if v is None]
        warn_key = f"warned_{row['job_id']}"
        warns = [] if problems else sanity_warnings(job.get("title", row["title"]), job.get("description", ""),
                                                    skills, {**answers, "_years": years.strip() or "none"})
        if problems:
            for p in problems:
                st.error(p)
        elif warns and st.session_state.get(warn_key) != (skills, years, answers):
            st.session_state[warn_key] = (skills, years, answers)
            st.warning("**Please double-check before saving:**\n\n" + "\n\n".join(f"- {w}" for w in warns)
                       + "\n\nFix the answer, or click **Save & next** again if your answer is right.")
        else:
            row.update(skills=skills.strip(), experience_years_min=years.strip() or "none",
                       notes=notes.strip(), **answers)
            ev._write_rows(rows)
            nxt = next((k for k, r in enumerate(rows) if not is_done(r)), None)
            st.session_state.i = nxt if nxt is not None else i
            st.toast(f"Saved job {i + 1}")
            st.rerun()
