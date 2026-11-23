Raw measurements for the function-workload experiments (AWS us-east-1, Nov 2026). Every row was checked against a reference hash (hash_ok).
grid_10types_8fn/<ec2 type>/fn_grid_<function>.csv : hybrid grid, 10 EC2 types x 8 functions, 3 repeats
memory_sweep/                                      : Lambda-only runs at 512/1024/3008 MB
calibration/<ec2 type>/fn_cal_<5|10|25>pct_<fn>.csv: short EC2-only calibration runs
size_scale_1x_5x_10x/                              : job-size runs (best share at 1x, 5x, 10x)
relay_5x/ relay_20x/                               : relay runs (modes lambda, vm_cold, static, relay, keep) and logs
relay_8vcpu/                                      : relay runs on 8-vCPU VMs (gzip, 40 chunks): t3.2xlarge (relay8_t3_adjusted.csv adds surplus credits) and m6i.2xlarge
overnight_queue/                                  : raw results of the 22-23 Nov overnight queue and follow-up runs (see README.txt inside)
