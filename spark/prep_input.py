"""Turn the postings CSV into cleaned text, one posting per line, for the Spark job.
Run on the SplitServe VM (needs workload.py beside it):
  python3 ~/prep_input.py ~/data/sample_postings.csv ~/data/postings.txt
"""
import sys
import workload as w

src, dst = sys.argv[1], sys.argv[2]
n = 0
with open(dst, "w", encoding="utf-8", newline="\n") as f:
    for raw in w.read_postings(src):
        f.write(w.clean(raw) + "\n")
        n += 1
print(n, "postings written to", dst)
