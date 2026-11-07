# Datasheet: job-posting sample used as the benchmark workload

Format follows "Datasheets for Datasets" (Gebru et al.). Items in [square brackets] must be confirmed by the author before submission.

## Motivation
- **Purpose:** a realistic, irregular text workload (skill extraction) for measuring cost and time of EC2, Lambda and hybrid EC2+Lambda configurations. The postings are an input to a systems benchmark, not a subject of study.
- **Created by:** the author, for the Smartpick-baseline research project (MSc Cloud Computing, National College of Ireland).
- **Funding:** none; AWS costs are covered by the author's own account.

## Composition
- **Source file:** `job_postings.csv`, 123,849 rows and 31 columns (job_id, company_name, title, description, salary fields, location, listing times, URLs, work type, experience level, skills_desc, and others). The column set matches the Kaggle dataset "LinkedIn Job Postings (2023 - 2024)" [confirm dataset page, version and download date].
- **Sample used:** 10,000 rows chosen by a seeded random shuffle (`src/make_sample.py`, seed 42). The sample file `data/sample_postings.csv` is kept off Git.
- **Minimised file:** `data/sample_postings_min.csv` keeps only the `description` column, which is the only field the workload reads. Output hashes are verified identical on the full and the minimised file (`src/minimise_sample.py`).
- **Skills vocabulary:** `data/skills.txt`, 60 hand-written skill terms, matched against the descriptions.
- **Personal data:** descriptions can contain incidental personal data. In the 10,000-description sample: e-mail addresses in 1,319, URLs in 1,701, and phone-like numbers in up to 909 (the phone pattern over-matches). Recruiter names may also appear. No individual is profiled, and no field is used to identify or rank people.
- **Sensitive categories:** none are targeted; free text may mention them incidentally.

## Collection process
- Collected by third parties (scraping of public LinkedIn listings) and redistributed on Kaggle with a CC0 tag [confirm licence text on the dataset page]. A CC0 tag does not override the source platform's terms of service. The author did not collect the data and holds no additional consent from the people named in it.

## Preprocessing
- Seeded sampling, then reduction to the `description` column. Text is lower-cased and cleaned by `workload.clean`; skills are counted by exact term matching. The reference output and its SHA-256 hash are recorded for each workload (skills, and the second "tokens" word-count workload).

## Uses
- **Intended:** timing and costing a fixed text workload across cloud configurations.
- **Not intended:** profiling people, recruiting or ranking decisions, or training models on posting text. Results about skills are not labour-market findings.
- **Known limits:** English-language, technology-heavy postings, one 10,000-posting sample, one point in time.

## Distribution
- The raw file and the sample are not redistributed (listed in `.gitignore`). The repository contains code, aggregated results and logs only.

## Maintenance
- Author: the project author. Retention: the sample, its S3 copies, AMI snapshots and instances are deleted on completion of the dissertation, no later than 1 February 2027. Aggregated results, code and logs are kept.
