Raw results of the overnight queue (22-23 Nov 2026) and the follow-up runs on 23 Nov. All on a t3.large controller, AWS us-east-1.
auto_s3xfer_01..10.json, auto_frac05_*.json, auto_pyaes.json, auto_thumb.json, auto_retrain_gzip.json : live tool runs (src/fn_auto.py)
    auto_frac05_* use a 5% calibration run. In auto_pyaes.json and auto_thumb.json the hash check was empty (no reference hash existed yet).
auto_hash_pyaes.json, auto_hash_thumb.json : the same two functions rerun on 23 Nov after the reference hashes were created; hash matches in both. They are separate runs, so the pick and the error differ from the first runs.
drift_01..12.csv, drift.log : 12 Lambda-only probes, 10 minutes apart (gzip, 700 items)
fn_fine_*.csv : finer EC2-share grid (5% steps)
fn_scale_gzip_1400.csv, fn_scale_gzip_2100.csv : job-size runs
fn_slices_*.csv : runs with 4 and 16 Lambda slices (the 8-slice column comes from the earlier grid)
fn_slices8_gzip.csv, fn_slices8_matmul_l.csv : the 8-slice run at EC2 share 0.4 (2 repeats each) that was missing from the first pass
queue.log : log of the queue
