// Check the JavaScript port against scikit-learn: node src/webapp/check_core.js
// Run python -m src.webapp.export_model first (writes the model and the Python reference outputs).
const fs = require("fs"), path = require("path");
const { createPipeline } = require("./pipeline_core.js");
const root = path.join(__dirname, "..", "..");
const P = createPipeline(JSON.parse(fs.readFileSync(path.join(root, "results", "pipeline_model.json"))));
const ex = JSON.parse(fs.readFileSync(path.join(__dirname, "pipeline_examples.json")));
const ref = JSON.parse(fs.readFileSync(path.join(root, "results", "pipeline_reference.json")));
let worst = 0;
ex.forEach((e, n) => {
  const t = P.run(e.title, e.updates);
  t.rows.forEach((r, k) => {
    const R = ref[n][k];
    const d = Math.max(Math.abs(r.p - R.p), ...P.model.locus.classes.map((c, i) => Math.abs(r.locus[c] - R.locus[i])), ...r.specQ.map((v, i) => Math.abs(v - (i ? Math.min(R.spec[0], R.spec[1]) : R.spec[0]))));
    worst = Math.max(worst, d);
  });
  console.log(e.name.padEnd(32), t.cause_stated, t.locus, t.specificity, t.top || "");
});
console.log("largest difference from Python:", worst.toExponential(2));
process.exit(worst < 1e-3 ? 0 : 1);
