"""Week 3: turn the analysis views into a short, numbers-backed insights report.

    python -m jobsintel.insights          # prints and saves reports/insights.md
"""
from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

log = logging.getLogger("jobsintel.insights")
OUT = Path("reports") / "insights.md"

QUERIES = {
    "counts": """
        SELECT (SELECT count(*) FROM jobs)          AS jobs_total,
               (SELECT count(*) FROM jobs_clean)    AS jobs_clean,
               (SELECT count(*) FROM jobs_analysis) AS jobs_analysed,
               (SELECT count(salary_mid) FROM jobs_analysis) AS jobs_with_salary,
               (SELECT min(first_seen)::date FROM jobs) AS since""",
    "skills": "SELECT skill, n_jobs, pct_of_jobs, median_salary FROM v_skill_demand LIMIT 20",
    "roles": "SELECT * FROM v_role_summary",
    "locations": "SELECT * FROM v_salary_by_location LIMIT 10",
    "premium": """
        SELECT skill, n_with, median_with, median_without,
               round(100.0 * (median_with - median_without) / NULLIF(median_without, 0), 1) AS premium_pct
        FROM v_skill_salary_premium WHERE median_without > 0
        ORDER BY premium_pct DESC NULLS LAST""",
    "london": """
        SELECT is_london, count(salary_mid) AS n,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY salary_mid)::numeric, -2) AS median
        FROM jobs_analysis WHERE salary_mid IS NOT NULL GROUP BY is_london""",
}


def _gbp(x) -> str:
    return "n/a" if x is None else f"£{float(x):,.0f}"


def _table(rows: list[dict], cols: list[tuple[str, str]]) -> list[str]:
    out = ["| " + " | ".join(h for _, h in cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        cells = []
        for key, head in cols:
            v = r.get(key)
            cells.append(_gbp(v) if "salary" in key or key.startswith("median") else ("" if v is None else str(v)))
        out.append("| " + " | ".join(cells) + " |")
    return out


def build_insights(d: dict) -> str:
    c = d["counts"][0]
    lines = [f"# What {c['jobs_total']:,} UK data job adverts say",
             f"*Generated {date.today():%d %b %Y} · data collected since {c['since']}*", "",
             "## Dataset", "",
             f"- **{c['jobs_total']:,}** adverts collected from Adzuna and Reed",
             f"- **{c['jobs_total'] - c['jobs_clean']:,}** removed as paid training-course ads or repeat postings",
             f"- **{c['jobs_analysed']:,}** data/ML roles with LLM-extracted fields; "
             f"**{c['jobs_with_salary']:,}** with an employer-stated annual salary", "",
             "## Key findings", ""]
    findings = []
    if d["skills"]:
        top = d["skills"][:3]
        findings.append("Most requested skills: " + ", ".join(
            f"**{s['skill']}** ({s['pct_of_jobs']}% of roles)" for s in top) + ".")
    london = {r["is_london"]: r for r in d.get("london", [])}
    if True in london and False in london and london[False]["median"]:
        diff = 100 * (float(london[True]["median"]) - float(london[False]["median"])) / float(london[False]["median"])
        findings.append(f"London roles advertise a median of **{_gbp(london[True]['median'])}** vs "
                        f"**{_gbp(london[False]['median'])}** elsewhere ({diff:+.0f}%).")
    prem = [p for p in d["premium"] if p["premium_pct"] is not None]
    if prem:
        best = prem[0]
        findings.append(f"Adverts asking for **{best['skill']}** have a median salary **{best['premium_pct']:+}%** "
                        f"higher than those that don't ({_gbp(best['median_with'])} vs {_gbp(best['median_without'])}, "
                        f"n={best['n_with']}).")
    roles = [r for r in d["roles"] if r["median_salary"] is not None]
    if roles:
        r = max(roles, key=lambda r: r["median_salary"])
        findings.append(f"Highest-paying role family: **{r['role_family']}** (median {_gbp(r['median_salary'])}).")
        v = max(d["roles"], key=lambda r: r["pct_visa_yes"] or 0)
        findings.append(f"Visa sponsorship is offered most often for **{v['role_family']}** roles "
                        f"({v['pct_visa_yes']}% of adverts); most adverts don't mention it.")
    lines += [f"{i}. {f}" for i, f in enumerate(findings, 1)]
    lines += ["", "## Top 20 skills", ""] + _table(d["skills"], [("skill", "Skill"), ("n_jobs", "Adverts"),
                                                               ("pct_of_jobs", "% of roles"), ("median_salary", "Median salary")])
    lines += ["", "## By role", ""] + _table(d["roles"], [("role_family", "Role"), ("n_jobs", "Adverts"),
                                                          ("median_salary", "Median salary"), ("pct_visa_yes", "% visa yes"),
                                                          ("pct_remote", "% remote"), ("pct_hybrid", "% hybrid")])
    lines += ["", "## Highest median salary by location (≥5 salaried adverts)", ""] + _table(
        d["locations"], [("location", "Location"), ("n_jobs", "Adverts"), ("median_salary", "Median salary")])
    lines += ["", "## Skill salary premium (≥15 salaried adverts)", "",
              "*Correlation, not causation: senior roles tend to list more specialist skills.*", ""] + _table(
        d["premium"][:15], [("skill", "Skill"), ("n_with", "n"), ("median_with", "Median with"),
                            ("median_without", "Median without"), ("premium_pct", "Premium %")])
    return "\n".join(lines) + "\n"


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from jobsintel.config import Settings
    settings = Settings()
    if not settings.database_url:
        log.error("DATABASE_URL not set")
        return 2
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
        data = {k: conn.execute(q).fetchall() for k, q in QUERIES.items()}
    report = build_insights(data)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(report)
    print(report)
    log.info("saved %s", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
