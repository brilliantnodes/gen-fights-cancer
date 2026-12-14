// Gen Fights Cancer static site. Reads data/cases.json (read back from the one record contract by tools/readback.py),
// data/backtest.json and data/contract.json. No trackers, no external requests. Research record, not for clinical use.
const GFC = {
  rows: null, byId: null, contract: null, bt: null,
  async load() {
    const [c, k, b] = await Promise.all([fetch("data/cases.json").then((r) => r.json()), fetch("data/contract.json").then((r) => r.json()),
      fetch("data/backtest.json").then((r) => r.json()).catch(() => null)]);
    GFC.rows = c.rows; GFC.contract = k; GFC.bt = b;
    GFC.byId = new Map();
    for (const r of c.rows) { GFC.byId.set(r.case_id.toUpperCase(), r); GFC.byId.set(r.source_id.toUpperCase(), r); }
    const rl = document.getElementById("record-line");
    if (rl) rl.innerHTML = `The record: one GenLayer contract, <a class="mono" href="${k.explorer}">${GFC.esc(k.address)}</a> (${GFC.esc(k.network)}, ${GFC.esc(k.version)}).`;
    return GFC;
  },
  esc: (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c])),
  short: {CONSISTENT: "Category fits the findings", UNDER_CALL: "Possible under-call", OVER_CALL: "Possible over-call",
    CANNOT_JUDGE: "Cannot judge", NO_CONSENSUS: "Validators split", NOT_CHECKED: "Not checked", PENDING: "Waiting"},
  words: {CONSISTENT: "The category leads to the next step the findings call for. The case is closed.",
    UNDER_CALL: "The findings call for a more urgent next step than the category gives. Sent to another human reader.",
    OVER_CALL: "The validators judged the category higher than the findings call for. Sent to another human reader; this flag is not reliable on its own (see Back-test).",
    CANNOT_JUDGE: "The findings are missing or contradict each other. Sent to another human reader.",
    NO_CONSENSUS: "The validators did not agree within 60 minutes. Sent to another human reader.",
    NOT_CHECKED: "Category 0 (more imaging) and 6 (known cancer) are not checked: the next step is already set.",
    PENDING: "Not reviewed yet."},
  next: {"0": "more imaging", "1": "routine screening", "2": "routine screening", "3": "short-term follow-up", "4": "biopsy", "4A": "biopsy", "4B": "biopsy", "4C": "biopsy", "5": "biopsy", "6": "treatment"},
  rule: {R1: "irregular mass shape", R2: "architectural distortion", R3: "spiculated margin", R4: "microlobulated margin", R5: "indistinct margin",
    R6: "fine linear branching calcifications", R7: "fine pleomorphic calcifications", R8: "amorphous calcifications", R9: "linear distribution",
    R10: "segmental distribution", R11: "cleared tool scored the exam high", B1: "only typically benign findings"},
  by: {RULE: "fixed rules in code", VALIDATORS: "validators (accepted by majority)", TIMEOUT: "timeout: no agreement in 60 minutes"},
  words_of: (codes) => codes.map((x) => x.toLowerCase().replace(/_/g, " ")).join(", "),
  card(r) {
    const o = r.outcome || "PENDING";
    const j = r.judgement || {};
    const hits = (r.rules_hits || []).map((h) => `${h} ${GFC.rule[h] || ""}`).join("; ") || "none";
    const range = j.expected_min ? `${j.expected_min}${j.expected_max && j.expected_max !== j.expected_min ? " to " + j.expected_max : ""}` : "";
    const res = r.result ? r.result.replace("BENIGN_WITHOUT_CALLBACK", "benign (no callback)").toLowerCase() : "not recorded";
    const tx = (h, t) => h ? `<a class="mono" href="https://explorer-studio.genlayer.com/tx/${GFC.esc(h)}">${t}</a>` : "";
    return `<div class="card"><div class="row"><span class="nct">${GFC.esc(r.case_id)}</span><span class="badge o-${GFC.esc(o)}">${GFC.esc(GFC.short[o] || o)}</span></div>
      <h3>${GFC.esc(GFC.words[o] || "")}</h3>
      <dl class="kv"><dt>Finding</dt><dd>${GFC.esc(r.type)}: ${GFC.esc(GFC.words_of(r.findings)) || "no descriptors"}</dd>
      <dt>Breast density</dt><dd>${GFC.esc(r.density || "not given")}</dd>
      <dt>Reader's category</dt><dd>BI-RADS ${GFC.esc(r.category)} (next step: ${GFC.esc(GFC.next[r.category] || "")})</dd>
      <dt>Rule hits</dt><dd>${GFC.esc(hits)}</dd>
      ${range ? `<dt>Validators expected</dt><dd>BI-RADS ${GFC.esc(range)}${(j.reasons || []).length ? "; " + GFC.esc(GFC.words_of(j.reasons)) : ""}${j.code === "A_SAME" ? " (same next step, so consistent)" : ""}</dd>` : ""}
      <dt>Decided by</dt><dd>${GFC.esc(GFC.by[r.decided_by] || "not yet")}</dd>
      <dt>Biopsy result (published)</dt><dd>${GFC.esc(res)}</dd></dl>
      <div class="fine">CBIS-DDSM ${GFC.esc(r.source_id)} · ${tx(r.submit_tx, "submitted")}${r.review_tx ? " · " + tx(r.review_tx, "reviewed") : ""}</div></div>`;
  },
};
