// The production sentence pipeline, ported from scikit-learn so it runs in the browser on the exported weights.
// Mirrors src/models/sentences.py (features, Ordinal) and src/evaluation/final_eval.py (sentence_fit_predict).
// Checked against Python by src/webapp/check_core.js.
function createPipeline(M) {
  const TOKEN = /[\p{L}\p{N}_]{2,}/gu;  // scikit-learn's default token pattern \b\w\w+\b
  const index = v => { const m = new Map(); v.terms.forEach((t, i) => m.set(t, i)); return m; };
  const S = { ...M.sentence, map: index(M.sentence) }, Cx = { ...M.context, map: index(M.context) };
  const nS = S.terms.length;
  const sig = z => 1 / (1 + Math.exp(-z));

  // TF-IDF exactly as TfidfVectorizer(sublinear_tf=True, norm="l2"): counts of in-vocabulary n-grams, 1 + ln(tf), times idf, unit length
  function tfidf(text, V, offset) {
    const toks = text.toLowerCase().match(TOKEN) || [];
    const grams = [...toks];
    if (V.ngram[1] >= 2) for (let i = 0; i + 1 < toks.length; i++) grams.push(toks[i] + " " + toks[i + 1]);
    const tf = new Map();
    for (const g of grams) { const j = V.map.get(g); if (j !== undefined) tf.set(j, (tf.get(j) || 0) + 1); }
    const out = [];
    let norm = 0;
    for (const [j, c] of tf) { const v = (1 + Math.log(c)) * V.idf[j]; out.push([j, v]); norm += v * v; }
    norm = Math.sqrt(norm) || 1;
    return out.map(([j, v]) => ({ j: j + offset, v: V.weight * v / norm, term: V.terms[j], ctx: offset > 0 }));
  }
  const dot = (x, coef, b) => x.reduce((s, f) => s + f.v * coef[f.j], b);
  const softmax = zs => { const m = Math.max(...zs), e = zs.map(z => Math.exp(z - m)), t = e.reduce((a, b) => a + b, 0); return e.map(v => v / t); };

  // Step 1: the incident as rows: title, then every sentence of every update, each with its neighbours
  function rows(title, updates) {
    const S0 = [["title", title]];
    updates.forEach((u, ui) => u.forEach((s, si) => S0.push([`${ui}.${si}`, s])));
    return S0.map(([key, text], k) => ({ key, text, update: key === "title" ? -1 : +key.split(".")[0],
      ctx: `${k ? S0[k - 1][1] : ""} || ${k + 1 < S0.length ? S0[k + 1][1] : ""}` }));
  }

  function run(title, updates) {
    const R = rows(title, updates);
    for (const r of R) {
      r.x = [...tfidf(r.text, S, 0), ...tfidf(r.ctx, Cx, nS)];                       // step 2
      r.p = sig(dot(r.x, M.cause.coef, M.cause.intercept));                            // step 3
      r.contrib = r.x.map(f => ({ term: f.term, ctx: f.ctx, c: f.v * M.cause.coef[f.j] })).sort((a, b) => Math.abs(b.c) - Math.abs(a.c));
      const lp = softmax(M.locus.coef.map((c, i) => dot(r.x, c, M.locus.intercept[i])));
      r.locus = Object.fromEntries(M.locus.classes.map((c, i) => [c, lp[i]]));        // step 5 (used only for cause sentences)
      const q = M.spec.map(m => sig(dot(r.x, m.coef, m.intercept)));
      q[1] = Math.min(q[0], q[1]);
      r.specQ = q; r.spec = 1 + q.filter(v => v > 0.5).length;                         // step 6
      r.hit = r.p >= M.threshold;
    }
    const hits = R.filter(r => r.hit);                                                 // step 4
    if (!hits.length) return { rows: R, hits, cause_stated: false, locus: "none", specificity: 0, totals: null };
    const w = {};
    for (const r of hits) for (const [l, v] of Object.entries(r.locus)) w[l] = (w[l] || 0) + r.p * v;
    const t = Object.values(w).reduce((a, b) => a + b, 0), share = Object.fromEntries(Object.entries(w).map(([l, v]) => [l, v / t]));
    const mixed = share.internal > M.mixed_share && share.external > M.mixed_share;
    const locus = mixed ? "mixed" : Object.keys(share).reduce((a, b) => share[a] >= share[b] ? a : b);
    const top = hits.reduce((a, b) => b.p > a.p ? b : a);
    return { rows: R, hits, cause_stated: true, locus, mixed, totals: share, specificity: Math.max(...hits.map(r => r.spec)), top: top.key };
  }

  // Splitting typed text into sentences: line breaks, then sentence-ending punctuation (times like 14:05 UTC. are kept whole)
  function split(text) {
    return text.split(/\r?\n/).flatMap(line => line.replace(/(\d{1,2}:\d{2}\s*(?:UTC|GMT|PST|PDT|EST|EDT)?)\./gi, "$1\u0000")
      .split(/(?<=[.!?])\s+(?=[A-Z0-9"“(])/).map(s => s.replace(/\u0000/g, ".").trim()).filter(Boolean));
  }
  return { run, split, model: M };
}
if (typeof module !== "undefined") module.exports = { createPipeline };
