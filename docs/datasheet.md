# Datasheet: job-posting sample used as the workload of the earlier skills phase

Format follows "Datasheets for Datasets" (Gebru et al.). Items in [square brackets] must be confirmed by the author before submission.

## Motivation
- **Purpose:** a realistic, irregular text workload (skill extraction) for measuring cost and time of EC2, Lambda and hybrid EC2+Lambda configurations. The postings are an input to a systems benchmark, not a subject of study.
- **Created by:** the author, for the Smartpick-baseline research project (MSc Cloud Computing, National College of Ireland).
- **Funding:** none; AWS costs are covered by the author's own account.

## Composition
- **Source file:** `job_postings.csv`, 123,849 rows and 31 columns (job_id, company_name, title, description, salary fields, location, listing times, URLs, work type, experience level, skills_desc, and others). The column set matches the Kaggle dataset "LinkedIn Job Postings (2023 - 2024)" by arshkon (https://www.kaggle.com/datasets/arshkon/linkedin-job-postings). The file used is Version 13 of the dataset, saved on the author's machine on 21 October 2026; the dataset is updated monthly, so a later download can differ. SHA-256 of the file used: `DE33F27C8D1B226014E0CEDE003404E9B0ACB66DB718671FDA9B3E3538ECA6EA` (516,843,769 bytes).
- **Sample used:** 10,000 rows chosen by a seeded random shuffle (`src/make_sample.py`, seed 42). The sample file `data/sample_postings.csv` is kept off Git; the description-only version `data/sample_postings_min.csv` is included in the repository.
- **Minimised file:** `data/sample_postings_min.csv` keeps only the `description` column, which is the only field the workload reads. Output hashes are verified identical on the full and the minimised file (`src/minimise_sample.py`).
- **Skills vocabulary:** `data/skills.txt`, 60 hand-written skill terms, matched against the descriptions.
- **Personal data:** descriptions can contain incidental personal data. In the 10,000-description sample: e-mail addresses in 1,319, URLs in 1,701, and phone-like numbers in up to 909 (the phone pattern over-matches). Recruiter names may also appear. No individual is profiled, and no field is used to identify or rank people.
- **Sensitive categories:** none are targeted; free text may mention them incidentally.

## Collection process
- Collected by third parties (scraping of public LinkedIn listings) and redistributed on Kaggle under the licence CC BY-SA 4.0 (licence field on the dataset page, 25 November 2026). The licence requires attribution and, for adapted material, the same licence. It does not override the source platform's terms of service. The author did not collect the data and holds no additional consent from the people named in it.

## Preprocessing
- Seeded sampling, then reduction to the `description` column. Text is lower-cased and cleaned by `workload.clean`; skills are counted by exact term matching. The reference output and its SHA-256 hash are recorded for each workload (skills, and the second "tokens" word-count workload).

## Uses
- **Intended:** timing and costing a fixed text workload across cloud configurations.
- **Not intended:** profiling people, recruiting or ranking decisions, or training models on posting text. Results about skills are not labour-market findings.
- **Known limits:** English-language, technology-heavy postings, one 10,000-posting sample, one point in time.

## Distribution
- The raw file and the full sample are not in the Git repository (listed in `.gitignore`). The description-only sample `data/sample_postings_min.csv` is included so the Spark steps can be repeated; it keeps the CC BY-SA 4.0 licence of the source data. The repository otherwise contains code, aggregated results and logs.
- For assessment, the submission package includes the raw file, `data/sample_postings.csv` and `data/sample_postings_min.csv`, with the checksum above. Attribution: arshkon, "LinkedIn Job Postings (2023 - 2024)", Kaggle, CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). The two sample files are adapted from the raw file (random selection, then reduction to the `description` column) and are shared under the same licence. The Python code and the results tables are the author's own work.

## Maintenance
- Author: the project author. Retention: the sample, its S3 copies, AMI snapshots and instances are deleted on completion of the dissertation, no later than 1 February 2027. Aggregated results, code and logs are kept.
