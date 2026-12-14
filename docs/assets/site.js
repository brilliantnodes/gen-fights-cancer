// Gen Fights Cancer static site. Reads data/<run>/cases.json, backtest.json and contract.json, read back from each record
// contract by tools/readback.py (runs: v04 after the audit, v03 before it). No trackers, no external requests.
// Research record, not for clinical use.
const GFC = {
  rows: null, byId: null, contract: null, bt: null, run: null,
  async get(run) {
    const f = (n) => fetch(`data/${run}/${n}.json`).then((r) => { if (!r.ok) throw new Error(n); return r.json(); });
    const [c, k, b] = await Promise.all([f("cases"), f("contract"), f("backtest")]);
    return {rows: c.rows, contract: k, bt: b, run};
  },
  async load() {
    let d;
    try { d = await GFC.get("v04"); } catch (e) { d = await GFC.get("v03"); }
    GFC.rows = d.rows; GFC.contract = d.contract; GFC.bt = d.bt; GFC.run = d.run;
    const c = d, k = d.contract;
    GFC.byId = new Map();
    for (const r of c.rows) { GFC.byId.set(r.case_id.toUpperCase(), r); GFC.byId.set(r.source_id.toUpperCase(), r); }
    const rl = document.getElementById("record-line");
    if (rl) rl.innerHTML = `Run ${GFC.esc(d.run === "v04" ? "v0.4" : "v0.3")}: GenLayer contract <a class="mono" href="${k.explorer}">${GFC.esc(k.address)}</a> (${GFC.esc(k.network)}, ${GFC.esc(k.version)}).`;
    return GFC;
  },
  esc: (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c])),
  short: {CONSISTENT: "Category fits the findings", UNDER_CALL: "Possible under-call", OVER_CALL: "Possible over-call",
    CANNOT_JUDGE: "Cannot judge", NO_CONSENSUS: "Validators split", NOT_CHECKED: "Not checked", PENDING: "Waiting"},
  words: {CONSISTENT: "The category leads to the next step the findings call for. The case is closed.",
    UNDER_CALL: "The written findings call for a more urgent next step than the category gives. Sent to another human reader.",
    OVER_CALL: "The category sends the patient to biopsy, but the validators found the written findings support routine screening only. Sent to another human reader.",
    CANNOT_JUDGE: "The findings are missing or contradict each other. Sent to another human reader.",
    NO_CONSENSUS: "The validators did not reach a majority on this case. Sent to another human reader.",
    NOT_CHECKED: "Category 0 (more imaging) and 6 (known cancer) are not checked: the next step is already set.",
    PENDING: "Not reviewed yet."},
  next: {"0": "more imaging", "1": "routine screening", "2": "routine screening", "3": "short-term follow-up", "4": "biopsy", "4A": "biopsy", "4B": "biopsy", "4C": "biopsy", "5": "biopsy", "6": "treatment"},
  rule: {R1: "irregular mass shape", R2: "architectural distortion", R3: "spiculated margin", R4: "microlobulated margin", R5: "indistinct margin",
    R6: "fine linear branching calcifications", R7: "fine pleomorphic calcifications", R8: "amorphous calcifications", R9: "linear distribution",
    R10: "segmental distribution", R11: "cleared tool scored the exam high", B1: "only typically benign findings"},
  code: {A_SAME: "same next step, so consistent", A_C3: "top of the range is 3; category 3 needs work-up facts the codes cannot show, so a biopsy category is consistent",
    M_SCHEMA: "the answer did not have the fixed shape", M_ERROR: "the model call failed", M_RANGE: "the range was reversed"},
  by: {RULE: "fixed rules in code", VALIDATORS: "validators (accepted by majority)", TIMEOUT: "no accepted review in the window, so sent to a human"},
  words_of: (codes) => codes.map((x) => x.toLowerCase().replace(/_/g, " ")).join(", "),
  card(r) {
    const o = r.final || r.outcome || "PENDING";
    const j = r.judgement || {};
    const hits = (r.rules_hits || []).map((h) => `${h} ${GFC.rule[h] || ""}`).join("; ") || "none";
    const range = j.expected_min ? `${j.expected_min}${j.expected_max && j.expected_max !== j.expected_min ? " to " + j.expected_max : ""}` : "";
    const res = r.result ? r.result.replace("BENIGN_WITHOUT_CALLBACK", "benign without callback (not biopsied)").toLowerCase() : "not recorded";
    const vt = {}; for (const v of Object.values(r.votes || {})) vt[v] = (vt[v] || 0) + 1;
    const votes = ["agree", "disagree", "timeout", "idle"].filter((k) => vt[k]).map((k) => `${vt[k]} ${k}`).join(", ");
    const tx = (h, t) => h ? `<a class="mono" href="https://explorer-studio.genlayer.com/tx/${GFC.esc(h)}">${t}</a>` : "";
    return `<div class="card"><div class="row"><span class="nct">${GFC.esc(r.case_id)}</span><span class="badge o-${GFC.esc(o)}">${GFC.esc(GFC.short[o] || o)}</span></div>
      <h3>${GFC.esc(GFC.words[o] || "")}</h3>
      <dl class="kv"><dt>Finding</dt><dd>${GFC.esc(r.type)}: ${GFC.esc(GFC.words_of(r.findings)) || "no descriptors"}</dd>
      <dt>Breast density</dt><dd>${GFC.esc(r.density || "not given")} (not used for the check)</dd>
      <dt>Reader's category</dt><dd>BI-RADS ${GFC.esc(r.category)} (next step: ${GFC.esc(GFC.next[r.category] || "")})</dd>
      <dt>Rule hits</dt><dd>${GFC.esc(hits)}</dd>
      ${range ? `<dt>Validators' range</dt><dd>BI-RADS ${GFC.esc(range)}${(j.reasons || []).length ? "; " + GFC.esc(GFC.words_of(j.reasons)) : ""}${GFC.code[j.code] ? " (" + GFC.esc(GFC.code[j.code]) + ")" : ""}</dd>` : ""}
      ${r.retried ? `<dt>Audit note</dt><dd>This case was in a review transaction that was not accepted, then reviewed again. Under the stated method it goes to a human; it is counted as no consensus.</dd>` : ""}
      ${votes ? `<dt>Validator votes</dt><dd>${GFC.esc(votes)}</dd>` : ""}
      <dt>Decided by</dt><dd>${GFC.esc(GFC.by[r.decided_by] || "not yet")}</dd>
      <dt>Published pathology label</dt><dd>${GFC.esc(res)}</dd></dl>
      <div class="fine">CBIS-DDSM ${GFC.esc(r.source_id)} · ${tx(r.submit_tx, "submitted")}${r.review_tx ? " · " + tx(r.review_tx, "reviewed") : ""}</div></div>`;
  },
};
