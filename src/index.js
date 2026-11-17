// AWS Lambda (Node.js) handler. Event: {"fn":"nodejson","start":0,"end":40}
const { process_range } = require("./nodejob.js");
exports.handler = async (event, context) => {
  const t0 = Date.now();
  const rows = process_range(event.start, event.end);
  return { fn: event.fn, start: event.start, end: event.end, items: rows.length, rows: rows,
           total_seconds: (Date.now() - t0) / 1000, memory_mb: parseInt(context.memoryLimitInMB, 10) };
};
