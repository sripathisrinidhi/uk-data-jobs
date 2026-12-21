# LLM extraction evaluation

Model: `gemini-flash-lite-latest` · Jobs scored: **50**

## Skills (micro-averaged over all job-skill pairs)

| Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|
| 60.6% | 84.6% | 70.6% | 209 | 136 | 38 |

- Most often **missed** (in label, not extracted): Machine Learning (6), CI/CD (4), APIs (4), LLMs (4), RAG (3), MLOps (3), Azure (3), Statistics (3), Generative AI (2), Looker (1)
- Most often **extra** (extracted, not in label): Google Analytics (2), Streamlit (2), GitHub Copilot (2), GCP (2), Infrastructure as Code (2), ELT (2), ETL (2), GitHub (2), FastAPI (2), DevOps (2)

## Other fields

| Field | Accuracy | n |
|---|---|---|
| seniority | 62.0% | 50 |
| work_mode | 78.0% | 50 |
| visa_sponsorship | 88.0% | 50 |
| role_family | 82.0% | 50 |
| experience_years_min | 92.0% | 50 |

## Errors (for error analysis)

**seniority**
- job 588 *Junior AI Developer*: label `intern`, LLM `junior`
- job 4433 *Quality Engineer*: label `junior`, LLM `senior`
- job 12610 *Trainee DevOps Engineer | No experience needed (Ref: 7501)*: label `intern`, LLM `junior`
- job 1170 *Security Data Engineer*: label `unknown`, LLM `senior`
- job 723 *Trainee Ai Engineer*: label `intern`, LLM `junior`
- job 7853 *Design Engineer*: label `unknown`, LLM `senior`
- job 461 *Data Scientist*: label `unknown`, LLM `senior`
- job 3817 *AI Python Engineer - Generative AI*: label `unknown`, LLM `senior`
- job 1513 *Project Engineer*: label `unknown`, LLM `senior`
- job 1185 *AI Software Engineer - DV Cleared*: label `unknown`, LLM `senior`
- job 537 *Senior Product Manager - Data*: label `manager`, LLM `senior`
- job 1381 *Field Motor Engineer - North West*: label `unknown`, LLM `senior`
- job 473 *Director of Artificial Intelligence (AI)*: label `senior`, LLM `manager`
- job 1549 *Head of Engineering – AI, MLOps & Cloud Platforms*: label `senior`, LLM `manager`
- job 501 *Data Scientist*: label `unknown`, LLM `junior`

**work_mode**
- job 588 *Junior AI Developer*: label `unknown`, LLM `remote`
- job 1089 *Lead ML Engineer*: label `remote`, LLM `hybrid`
- job 5216 *AI Lead*: label `remote`, LLM `hybrid`
- job 3817 *AI Python Engineer - Generative AI*: label `onsite`, LLM `hybrid`
- job 1513 *Project Engineer*: label `onsite`, LLM `unknown`
- job 1381 *Field Motor Engineer - North West*: label `unknown`, LLM `remote`
- job 473 *Director of Artificial Intelligence (AI)*: label `onsite`, LLM `unknown`
- job 1467 *Acoustic Engineer*: label `onsite`, LLM `unknown`
- job 1520 *Automation Engineer*: label `unknown`, LLM `onsite`
- job 1312 *Data Engineer*: label `onsite`, LLM `hybrid`
- job 17472 *Maintenance Manager - Analytics*: label `unknown`, LLM `onsite`

**visa_sponsorship**
- job 790 *Marketing Analyst (EMEA)*: label `unknown`, LLM `no`
- job 1096 *Data Engineer*: label `yes`, LLM `no`
- job 477 *Work From Home AI Rater - English*: label `yes`, LLM `no`
- job 461 *Data Scientist*: label `unknown`, LLM `no`
- job 1119 *Lead Data Engineer*: label `unknown`, LLM `no`
- job 1256 *Principal Engineer (Microsoft)*: label `unknown`, LLM `no`

**role_family**
- job 588 *Junior AI Developer*: label `data_scientist`, LLM `ai_engineer`
- job 1089 *Lead ML Engineer*: label `data_scientist`, LLM `ml_engineer`
- job 1426 *Business Analysis Practice Manager*: label `other`, LLM `data_analyst`
- job 6870 *Data Manager - Customer Data & Analytics*: label `other`, LLM `data_analyst`
- job 488 *Senior Data Architect*: label `other`, LLM `data_engineer`
- job 1233 *Software Engineer (GenAI)*: label `other`, LLM `ai_engineer`
- job 1124 *Senior Technical Learning Specialist - Data & AI*: label `ai_engineer`, LLM `data_scientist`
- job 9427 *Solutions Analyst*: label `data_analyst`, LLM `ai_engineer`
- job 15986 *Neo4j Engineer*: label `other`, LLM `data_engineer`

**experience_years_min**
- job 588 *Junior AI Developer*: label `2`, LLM `0`
- job 12610 *Trainee DevOps Engineer | No experience needed (Ref: 7501)*: label `None`, LLM `0`
- job 723 *Trainee Ai Engineer*: label `None`, LLM `0`
- job 1518 *Platform Engineer*: label `None`, LLM `5`
