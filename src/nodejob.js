// Node.js function workload: JSON serialise / parse / re-serialise, then SHA-256 of the result.
// Idea from FunctionBench "json-serdes" and SeBS "graph/JSON" style functions.
// Usage on EC2:  node nodejob.js START END     (prints JSON rows)
// Same code runs in the Lambda handler (index.js). Only whole numbers and strings, so output is exact everywhere.
const crypto = require("crypto");

function makeDoc(i) {
  let x = (i * 2654435761 + 12345) % 2147483647;
  const next = () => { x = (x * 48271) % 2147483647; return x; };
  const rows = [];
  for (let r = 0; r < 4000; r++) {
    rows.push({ id: r, k: "key" + (next() % 5000), v: next() % 100000,
                tags: [next() % 50, next() % 50, next() % 50], note: "n" + next() });
  }
  return { item: i, rows: rows };
}

function item(i) {
  const doc = makeDoc(i);
  let s = JSON.stringify(doc);
  for (let pass = 0; pass < 3; pass++) {
    const d = JSON.parse(s);
    d.rows.sort((a, b) => (a.v - b.v) || (a.id - b.id));
    d.pass = pass;
    s = JSON.stringify(d);
  }
  return crypto.createHash("sha256").update(s).digest("hex").slice(0, 16);
}

function process_range(start, end) {
  const rows = [];
  for (let i = start; i < end; i++) rows.push([i, item(i)]);
  return rows;
}

module.exports = { process_range };

if (require.main === module) {
  const rows = process_range(parseInt(process.argv[2], 10), parseInt(process.argv[3], 10));
  process.stdout.write(JSON.stringify(rows));
}
