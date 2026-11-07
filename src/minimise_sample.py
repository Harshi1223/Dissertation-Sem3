"""Data minimisation (GDPR Art. 5(1)(c)): keep only the text column(s) the workload reads.
    python src\\minimise_sample.py data\\sample_postings.csv data\\sample_postings_min.csv
Then proves the minimised file gives the SAME workload input (so the same output hash), and reports how many
descriptions contain an e-mail address, URL or phone-like number (counts only, nothing is printed or changed).
Run from the project root.
"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import workload as w

src, dst = sys.argv[1], sys.argv[2]
csv.field_size_limit(sys.maxsize)
with open(src, newline="", encoding="utf-8") as f:
    r = csv.DictReader(f)
    all_cols = list(r.fieldnames)
    keep = [c for c in w.TEXT_COLUMNS if c in all_cols]
    if not keep:
        raise SystemExit(f"none of {w.TEXT_COLUMNS} in {all_cols}")
    rows = [{c: row[c] for c in keep} for row in r]
with open(dst, "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=keep, lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)
print(f"kept columns   : {keep}")
print(f"dropped columns: {[c for c in all_cols if c not in keep]}")
print(f"rows written   : {len(rows)}")

a = [w.clean(x) for x in w.read_postings(src)]
b = [w.clean(x) for x in w.read_postings(dst)]
print("workload input identical (same text, same order):", a == b, f"({len(a)} postings)")

em = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
url = re.compile(r"https?://|www\.")
ph = re.compile(r"(?<!\d)(?:\+?\d[\d ()-]{8,}\d)(?!\d)")
n = len(a)
print("descriptions containing an e-mail address:", sum(bool(em.search(t)) for t in a), "of", n)
print("descriptions containing a URL            :", sum(bool(url.search(t)) for t in a), "of", n)
print("descriptions containing a phone-like number:", sum(bool(ph.search(t)) for t in a), "of", n)