"""Rewrites evaluative wording in committed docs (25 Nov 2026): observations with numbers, no 'better' / 'win' / 'clear'.
Run from the project root:   python3 scripts/apply_wording_patch.py
Each edit replaces one exact string that must occur exactly once. An edit whose old string is missing is reported as
'skipped (already applied or text changed)'; nothing else is touched. Use `git diff` to review before committing."""
import os, sys

EDITS = [
 ("README.md",
  "choose the EC2/Lambda split better than Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?",
  "choose an EC2/Lambda split within the allowed slowdown, and how do its in-bound share and cost regret compare with Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?"),
 ("docs/rq_map.md",
  "choose the EC2/Lambda split better than Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?",
  "choose an EC2/Lambda split within the allowed slowdown, and how do its in-bound share and cost regret compare with Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?"),
 ("docs/rq_map.md",
  "does a wider search space find better picks than the baseline's restricted one?",
  "does a wider search space change the in-bound share or cost regret of the picks, compared with the baseline's restricted one?"),
 ("docs/rq_map.md",
  "does cheapest within (1 + epsilon) of the best time give a good trade-off as epsilon changes?",
  "what trade-off between time and cost does cheapest within (1 + epsilon) of the best time give as epsilon changes?"),
 ("docs/smartpick_fidelity.md",
  "among the feasible ones it is level with Ours (2.5 vs 2.3%), and at epsilon 0.5 slightly better (1.7 vs 2.9%). Ours is better at epsilon 1.0 (0.2 vs 10.3%). Part of Ours' advantage over the published Cocoa and Smartpick therefore comes from the calibration step, and the report should say so.",
  "among the feasible ones its regret is 2.5% against 2.3% for Ours; at epsilon 0.5 it is 1.7% against 2.9%; at epsilon 1.0 Ours has 0.2% against 10.3%. Part of the gap between Ours and the published Cocoa and Smartpick therefore comes from the calibration step, and the report should say so."),
 ("docs/relay_run.md",
  "looks much better for relay** (33% cheaper than Lambda-only). That figure is wrong",
  "shows relay 33% cheaper than Lambda-only**. That figure is wrong"),
 ("docs/overnight_checks.md",
  "The V shape is clear in both functions: time falls to a minimum",
  "In both functions time falls to a minimum"),
 ("docs/overnight_checks.md",
  "The 3-repeat ranges are narrow and the V is clear.",
  "The 3-repeat ranges are narrow, and the minimum and the near-linear rise appear in the repeat means."),
 ("docs/limitation_options.md",
  "## 17. The relay is our own implementation and never beat Lambda-only",
  "## 17. The relay is our own implementation; against Lambda-only the result depends on the instance"),
]

def main():
    applied = skipped = 0
    for path, old, new in EDITS:
        if not os.path.exists(path):
            print("MISSING FILE:", path); skipped += 1; continue
        s = open(path, encoding="utf-8").read()
        n = s.count(old)
        if n == 1:
            open(path, "w", encoding="utf-8", newline="").write(s.replace(old, new)); applied += 1
            print("applied  ", path)
        else:
            skipped += 1; print(f"skipped  {path} (found {n} times: already applied or text changed)")
    print(f"\n{applied} applied, {skipped} skipped")

if __name__ == "__main__":
    main()
