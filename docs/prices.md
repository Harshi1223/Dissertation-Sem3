# Prices used (USD, Linux on-demand, us-east-1)

Prices change, so each source and check date is recorded. The cost model uses these values for EC2 hourly price, Lambda GB-seconds and Lambda requests.

## EC2 on-demand
| Type | USD per hour | Source and date |
|---|---|---|
| t3.small | 0.0208 | AWS Price List API, 6 Nov 2026 (matches the AWS pricing page value used on 21 Oct 2026) |
| t3.medium | 0.0416 | AWS Price List API, 6 Nov 2026 |
| t3.large | 0.0832 | AWS Price List API, 6 Nov 2026; re-checked 23 Nov 2026 |
| t3.2xlarge | 0.3328 | AWS Price List API, 23 Nov 2026 (relay runs, `docs/relay_run.md`) |
| t3a.medium | 0.0376 | AWS Price List API, 6 Nov 2026 |
| t3a.large | 0.0752 | AWS Price List API, 6 Nov 2026 |
| m5.large | 0.096 | AWS Price List API, 6 Nov 2026 |
| m6i.large | 0.096 | AWS Price List API, 6 Nov 2026 |
| m7i.large | 0.1008 | AWS Price List API, 6 Nov 2026 |
| c5.large | 0.085 | AWS Price List API, 6 Nov 2026 |
| c6i.large | 0.085 | AWS Price List API, 6 Nov 2026 |
| c7i.large | 0.08925 | AWS Price List API, 6 Nov 2026 |
| c7i.2xlarge | 0.357 | AWS Price List API, 23 Nov 2026 (live tool, `docs/report_tables.md` section 5b) |
| c7a.large | 0.10264 | AWS Price List API, 6 Nov 2026 |
| c8i.large | 0.09371 | AWS Price List API, 6 Nov 2026 |
| r6i.large | 0.126 | AWS Price List API, 6 Nov 2026 |

## Lambda (x86)
- 0.0000166667 USD per GB-second; 0.0000002 USD per request (AWS Lambda pricing page, x86, first 6B GB-s tier; rechecked 8 Nov 2026, unchanged).

## Not included
- EBS storage, data transfer, S3 requests, CloudWatch, and idle or boot time are excluded; cost counts compute time only. Cost Explorer is not used for the per-run figures.

## Re-check
- On 23 Nov 2026 the t3.large, t3.2xlarge and c7i.2xlarge prices were re-checked against the AWS Price List API and match. m6i.2xlarge ($0.384, relay runs) is 4 times the m6i.large price and was not looked up separately.
- All 14 EC2 prices were checked against the AWS Price List API on 6 Nov 2026 and match the values in data/instance_features.csv. Re-check before the freeze and update the date; if a price changed, recompute costs from the measured times.
