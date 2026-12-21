"""UK Data Jobs dashboard.

    streamlit run dashboard/app.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobsintel.config import Settings  # noqa: E402

st.set_page_config(page_title="UK Data Jobs Intelligence", page_icon="📊", layout="wide")


SECRETS_PROBLEM = None


def _dsn() -> str | None:
    global SECRETS_PROBLEM
    try:
        for key in ("READER_URL", "DATABASE_URL"):  # Streamlit Cloud; READER_URL = read-only DB user
            if key in st.secrets:
                return str(st.secrets[key]).strip()
        keys = list(st.secrets.keys())
        if keys:
            SECRETS_PROBLEM = (f"Secrets found ({', '.join(keys)}) but no key named READER_URL or DATABASE_URL. "
                               "The line must start with: READER_URL = \"postgresql://...\"")
    except FileNotFoundError:
        pass  # running locally without secrets.toml
    except Exception as exc:
        SECRETS_PROBLEM = (f"Could not read Secrets ({type(exc).__name__}). Check the format: one line, "
                           "DATABASE_URL = \"postgresql://...\" with double quotes.")
    return os.getenv("READER_URL") or Settings().database_url or os.getenv("DATABASE_URL")


@st.cache_data(ttl=3600, show_spinner="Loading jobs from the database...")
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    import psycopg
    with psycopg.connect(_dsn()) as conn:
        cur = conn.execute("""
            SELECT id, title, company, location, first_seen::date AS first_seen, skills,
                   experience_years_min, seniority, work_mode, visa_sponsorship, role_family,
                   salary_mid::float AS salary_mid, is_london
            FROM jobs_analysis""")
        jobs = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        cur = conn.execute("SELECT first_seen::date AS day, count(*) AS new_jobs FROM jobs_clean GROUP BY 1 ORDER BY 1")
        daily = pd.DataFrame(cur.fetchall(), columns=["day", "new_jobs"])
    return jobs, daily


if not _dsn():
    st.error(SECRETS_PROBLEM or "DATABASE_URL is not set. Locally: add it to .env. "
             "On Streamlit Cloud: Manage app → Settings → Secrets.")
    st.stop()

jobs, daily = load()

st.title("📊 UK Data Jobs Intelligence")
st.caption("Live UK data & ML job adverts from Adzuna and Reed, enriched with an LLM. "
           "Training-course ads and repeat postings removed.")

# ---------- filters ----------
with st.sidebar:
    st.header("Filters")
    roles = sorted(jobs["role_family"].dropna().unique())
    pick_roles = st.multiselect("Role", roles, default=roles)
    seniorities = sorted(jobs["seniority"].dropna().unique())
    pick_sen = st.multiselect("Seniority", seniorities, default=seniorities)
    where = st.radio("Location", ["All UK", "London only", "Outside London"])
    pick_mode = st.multiselect("Work mode", sorted(jobs["work_mode"].dropna().unique()),
                               default=sorted(jobs["work_mode"].dropna().unique()))

df = jobs[jobs["role_family"].isin(pick_roles) & jobs["seniority"].isin(pick_sen) & jobs["work_mode"].isin(pick_mode)]
if where == "London only":
    df = df[df["is_london"]]
elif where == "Outside London":
    df = df[~df["is_london"]]

if df.empty:
    st.warning("No jobs match these filters.")
    st.stop()

# ---------- KPIs ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Jobs (after filters)", f"{len(df):,}")
med = df["salary_mid"].median()
k2.metric("Median salary", "n/a" if pd.isna(med) else f"£{med:,.0f}", help="Employer-stated annual salaries only")
n_visa = int((df["visa_sponsorship"] == "yes").sum())
k3.metric("Offer visa sponsorship", f"{n_visa / len(df):.1%}",
          delta=f"{n_visa:,} advert{'s' if n_visa != 1 else ''}", delta_color="off",
          help="Share of adverts that explicitly offer sponsorship. Most adverts don't mention it at all.")
k4.metric("Remote or hybrid", f"{df['work_mode'].isin(['remote', 'hybrid']).mean():.0%}")

# ---------- skills ----------
skills = df[["id", "skills", "salary_mid"]].explode("skills").dropna(subset=["skills"])
top = (skills.groupby("skills")
       .agg(adverts=("id", "nunique"), median_salary=("salary_mid", "median"))
       .sort_values("adverts", ascending=False).head(20))
top["% of roles"] = (100 * top["adverts"] / len(df)).round(1)

left, right = st.columns([3, 2])
with left:
    st.subheader("Top 20 skills")
    st.bar_chart(top["% of roles"], horizontal=True, y_label="% of adverts", x_label="")
with right:
    st.subheader("Skill → median salary")
    st.dataframe(top[["adverts", "% of roles", "median_salary"]].style.format(
        {"median_salary": lambda v: "n/a" if pd.isna(v) else f"£{v:,.0f}"}), use_container_width=True)

# ---------- salary ----------
c1, c2 = st.columns(2)
with c1:
    st.subheader("Median salary by role")
    by_role = df.groupby("role_family")["salary_mid"].median().dropna().sort_values()
    st.bar_chart(by_role, horizontal=True, x_label="£ per year", y_label="")
with c2:
    st.subheader("Median salary by location")
    loc = df.dropna(subset=["salary_mid"]).groupby("location")["salary_mid"].agg(["median", "count"])
    loc = loc[loc["count"] >= 5].sort_values("median").tail(12)["median"]
    if loc.empty:
        st.info("Not enough salaried adverts per location yet.")
    else:
        st.bar_chart(loc, horizontal=True, x_label="£ per year", y_label="")

# ---------- skill checker ----------
st.subheader("🔎 Which jobs want my skills?")
all_skills = sorted(skills["skills"].unique())
mine = st.multiselect("Pick skills you have", all_skills,
                      default=[s for s in ["Python", "SQL"] if s in all_skills])
if mine:
    match = df[df["skills"].apply(lambda s: set(mine).issubset(set(s or [])))]
    st.write(f"**{len(match):,}** adverts ask for all of: {', '.join(mine)}")
    gaps = (match[["id", "skills"]].explode("skills")
            .query("skills not in @mine")["skills"].value_counts().head(10))
    if not gaps.empty:
        st.caption("Skills these adverts ask for most that you didn't pick:")
        st.bar_chart(gaps, horizontal=True, y_label="", x_label="adverts")
    st.dataframe(match[["title", "company", "location", "seniority", "work_mode", "visa_sponsorship", "salary_mid"]]
                 .rename(columns={"salary_mid": "salary"}).head(50), use_container_width=True, hide_index=True)

# ---------- volume ----------
st.subheader("New adverts per day")
st.line_chart(daily.set_index("day")["new_jobs"])

st.caption("Built by Srinidhi · Python, PostgreSQL, Gemini structured outputs, Streamlit · "
           "Job data: Jobs by Adzuna, Reed.co.uk")
