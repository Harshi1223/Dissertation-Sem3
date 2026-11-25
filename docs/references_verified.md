# References, verified 25 Nov 2026 (risk items 24 and 29)

| Reference | Verified | Open |
|---|---|---|
| Mohapatra, A. D. and Oh, K. 2023. Smartpick. 24th International Middleware Conference, pp. 29-42, DOI 10.1145/3590140.3592850 | Authors, venue, year, pages and DOI from the OpenAlex record, consistent with the PDF | none |
| Oh, K. and Song, M. 2021. Cocoa: Towards a Scalable Compute Cost-aware Data Analytics System. IEEE IC2E, pp. 110-117, DOI 10.1109/IC2E52221.2021.00025 | From the PDF read on 25 Nov | none |
| Jain, A. et al. 2020. SplitServe: Efficiently Splitting Apache Spark Jobs Across FaaS and IaaS. Middleware 2020, pp. 236-250, DOI 10.1145/3423211.3425695 | Title, venue, year, pages and DOI from the Penn State record | Author order: Penn State lists Aman Jain, Bhuvan Urgaonkar, Ata F. Baarzi, Nader Alfares, George Kesidis, Mahmut Kandemir; `gap_and_baseline_check.md` has Jain, Baarzi, Kesidis, Urgaonkar, Alfares, Kandemir. Check once on the ACM page before the final list |
| Copik, M., Kwasniewski, G., Besta, M., Podstawski, M. and Hoefler, T. 2021. SeBS: A Serverless Benchmark Suite for Function-as-a-Service Computing. Middleware '21, Quebec City, 6-10 Dec 2021. ACM, 15 pages, DOI 10.1145/3464298.3476133 | Authors, title, venue, date, page count and DOI from the authors' PDF | Printed page range not on the sources I could open; cite the DOI and "15 pages" |
| AWS Lambda pricing page (aws.amazon.com/lambda/pricing, read 25 Nov 2026) | Worked examples give x86 duration USD 0.0000166667 per GB-second (US East, N. Virginia) and USD 0.20 per million requests, matching `src/fn_run.py` | The duration billing granularity is not stated in the part of the page I could read. Do not state it as a fact in the report; say "duration and request prices as listed on the AWS Lambda pricing page, read 25 Nov 2026" |

## c7i.2xlarge hardware (risk item 29)

Checked against the AWS EC2 C7i page and a price mirror on 25 Nov 2026: 8 vCPUs, 16 GiB memory, 4th-generation Intel Xeon Scalable (Sapphire Rapids), network up to 12.5 Gbps, EBS bandwidth up to 10 Gbps, on-demand USD 0.357 per hour (us-east-1, Linux). The price matches `docs/report_tables.md` section 4. Cite the AWS C7i page and the date.

Still open under item 29: the in-bound against regret column mapping.
