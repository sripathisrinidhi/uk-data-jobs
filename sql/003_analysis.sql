-- Week 3: analysis layer (idempotent). Cleaning lives here so every chart uses the same rules.

-- 1) Clean job set: drop paid training-course adverts and repeated postings of the same advert.
CREATE OR REPLACE VIEW jobs_clean AS
SELECT DISTINCT ON (lower(title), lower(coalesce(company, '')), coalesce(description_hash, md5(description)))
       j.*
FROM jobs j
WHERE NOT (
       j.description ILIKE '%training course%'
    OR j.description ILIKE '%fees apply%'
    OR j.description ILIKE '%your money back%'
    OR j.company ILIKE '%ITOL Recruit%'
    OR j.company ILIKE '%IT Career Switch%'
)
ORDER BY lower(title), lower(coalesce(company, '')), coalesce(description_hash, md5(description)), first_seen;

-- 2) Clean + enriched + a usable salary (annual, employer-stated) in one place.
CREATE OR REPLACE VIEW jobs_analysis AS
SELECT e.id, e.source, e.title, e.company, e.location, e.location_area, e.first_seen, e.posted_at,
       e.skills, e.experience_years_min, e.seniority, e.work_mode, e.visa_sponsorship, e.role_family,
       CASE WHEN NOT e.salary_is_predicted AND e.salary_period = 'annual'
                 AND coalesce(e.salary_min, e.salary_max) IS NOT NULL
            THEN (coalesce(e.salary_min, e.salary_max) + coalesce(e.salary_max, e.salary_min)) / 2.0
       END AS salary_mid,
       coalesce(e.location ILIKE '%london%' OR 'London' = ANY(e.location_area), false) AS is_london
FROM jobs_enriched e
JOIN jobs_clean c ON c.id = e.id
WHERE e.role_family <> 'other';

-- 3) Which skills are asked for most.
CREATE OR REPLACE VIEW v_skill_demand AS
WITH total AS (SELECT count(*)::numeric AS n FROM jobs_analysis)
SELECT s.skill,
       count(*)                                                        AS n_jobs,
       round(100 * count(*) / NULLIF((SELECT n FROM total), 0), 1)     AS pct_of_jobs,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY a.salary_mid)::numeric, -2) AS median_salary
FROM jobs_analysis a, unnest(a.skills) AS s(skill)
GROUP BY s.skill
ORDER BY n_jobs DESC;

-- 4) Role-level summary.
CREATE OR REPLACE VIEW v_role_summary AS
SELECT role_family,
       count(*)                                                                    AS n_jobs,
       count(salary_mid)                                                           AS n_with_salary,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY salary_mid)::numeric, -2) AS median_salary,
       round(100.0 * avg((visa_sponsorship = 'yes')::int), 1)                      AS pct_visa_yes,
       round(100.0 * avg((visa_sponsorship = 'no')::int), 1)                       AS pct_visa_no,
       round(100.0 * avg((work_mode = 'remote')::int), 1)                          AS pct_remote,
       round(100.0 * avg((work_mode = 'hybrid')::int), 1)                          AS pct_hybrid
FROM jobs_analysis
GROUP BY role_family
ORDER BY n_jobs DESC;

-- 5) Median salary by location (only places with enough salaried adverts).
CREATE OR REPLACE VIEW v_salary_by_location AS
SELECT location,
       count(*) AS n_jobs,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY salary_mid)::numeric, -2) AS median_salary
FROM jobs_analysis
WHERE salary_mid IS NOT NULL AND location IS NOT NULL
GROUP BY location
HAVING count(*) >= 5
ORDER BY median_salary DESC;

-- 6) Salary premium: median salary of jobs asking for a skill vs jobs that don't.
--    Descriptive only (correlation, not causation): senior roles list more skills.
CREATE OR REPLACE VIEW v_skill_salary_premium AS
WITH salaried AS (SELECT id, skills, salary_mid FROM jobs_analysis WHERE salary_mid IS NOT NULL),
skills AS (
    SELECT s.skill FROM salaried, unnest(skills) AS s(skill)
    GROUP BY s.skill HAVING count(*) >= 15
)
SELECT k.skill,
       count(*) FILTER (WHERE k.skill = ANY(x.skills))                AS n_with,
       count(*) FILTER (WHERE NOT k.skill = ANY(x.skills))            AS n_without,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY x.salary_mid)
             FILTER (WHERE k.skill = ANY(x.skills))::numeric, -2)     AS median_with,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY x.salary_mid)
             FILTER (WHERE NOT k.skill = ANY(x.skills))::numeric, -2) AS median_without
FROM skills k CROSS JOIN salaried x
GROUP BY k.skill;
