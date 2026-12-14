const $ = (s) => document.querySelector(s),
  main = $("#main"),
  modal = $("#modal");
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (n) =>
  `<svg class="ico" aria-hidden="true"><use href="/icons.svg#${n}"></use></svg>`;
const labels = ["All pairs", "Matched", "Needs review", "Rejected"],
  symbols = ["layers", "circle-check", "clock-3", "circle-x"];
let uid = localStorage.pairwise || "sample",
  data,
  datasets,
  tab = 0,
  query = "",
  page = 0,
  sort = 0,
  source = "",
  min = 0,
  checked = new Set(),
  timer;
const num = (x) => x.toLocaleString("en-US"),
  pct = (x) => (100 * x).toFixed(1) + "%";
const badge = (x) => `<span class="badge t${labels.indexOf(x)}">${x}</span>`;
const meter = (v, c = 0) =>
  `<span class="meter t${c}"><i style="width:${v}%"></i></span>`;
const button = (action, svg, label = "", cls = "") =>
  `<button class="${cls}" data-act="${action}" aria-label="${label || action}">${svg ? icon(svg) : ""}${label}</button>`;
const api = async (url, options = {}) => {
  const r = await fetch("/api/" + url, {
    ...options,
    headers: { "X-Pairwise": "1", ...options.headers },
  });
  const body = await r.json();
  if (!r.ok) throw Error(body.detail || "Request failed");
  return body;
};
function toast(text) {
  clearTimeout(timer);
  $("#toast").textContent = text;
  $("#toast").style.display = "block";
  timer = setTimeout(() => ($("#toast").style.display = "none"), 3200);
}
function fail(e) {
  if (modal.open) {
    modal.querySelector(".error").textContent = e.message;
  } else toast(e.message);
}
function show(title, body, drawer = false) {
  modal.className = drawer ? "drawer" : "";
  modal.innerHTML = `<div class="detailHead"><h2>${title}</h2>${button("close", "x", "", "plain")}</div>${body}<p role="alert" class="error"></p>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function reset() {
  tab = page = sort = min = 0;
  query = source = "";
  checked.clear();
}
async function load() {
  datasets = await api("datasets");
  if (!datasets.some((d) => d.id === uid)) uid = "sample";
  data = await api("datasets/" + uid);
  render();
}
function cards() {
  return (
    '<div class="grid">' +
    labels
      .map((label, i) => {
        const set = data.pairs.filter((p) => !i || p.status === label);
        const hist = Array(12).fill(0);
        set.forEach((p) => hist[Math.min(11, Math.floor(p.score * 0.12))]++);
        const max = Math.max(...hist, 1);
        return `<div class="metric t${i}"><div><span class="tile">${icon(symbols[i])}</span>${i ? label : "Total pairs"}</div><strong>${num(set.length)}</strong><div class="spark" title="Score distribution · 0 to 100">${hist.map((n, j) => `<i title="${Math.round((j * 100) / 12)}–${Math.round(((j + 1) * 100) / 12)}% · ${n} pairs" style="height:${n ? Math.round(7 + 29 * Math.sqrt(n / max)) : 4}px;opacity:${n ? 0.86 : 0.18}"></i>`).join("")}</div></div>`;
      })
      .join("") +
    "</div>"
  );
}
function heading(title, subtitle) {
  return `<div class="heading"><div><h1>${title}</h1>${subtitle}</div><div class="actions">${button("export", "download", "Export")}${button("import", "upload", "Import data", "primary")}</div></div>`;
}
function render() {
  const view = location.hash.slice(1) || "matches";
  document.querySelector("nav").innerHTML = ["Matches", "Datasets", "Analytics"]
    .map(
      (n, i) =>
        `<a class="${view === n.toLowerCase() ? "active" : ""}" href="#${n.toLowerCase()}">${icon(["git-compare-arrows", "database", "chart-no-axes-column"][i])}${n}</a>`,
    )
    .join("");
  if (view === "analytics") return analytics().catch(fail);
  if (view === "datasets") {
    main.innerHTML =
      heading(
        "Datasets",
        "<p>Choose a local workspace to review its matches.</p>",
      ) +
      `<div class="card"><h2>Local datasets</h2>${choices()}</div><div class="card"><h2>${esc(data.name)}</h2><p>${data.demo ? "Fictional sample data · " : ""}${data.model} · ${data.threshold}% match threshold</p><table><tr><th>Source</th><th>Records</th><th>Missing address</th><th>Missing name</th></tr>${[
        1, 2, 3,
      ]
        .map((i) => {
          let r = Object.values(data.items).filter((v) => v.source === i);
          return r.length
            ? `<tr><td>${i === 1 ? "Reference" : "Source " + i}</td><td>${num(r.length)}</td><td>${r.filter((x) => !x.address).length}</td><td>${r.filter((x) => !x.name).length}</td></tr>`
            : "";
        })
        .join("")}</table></div>`;
    return;
  }
  main.innerHTML =
    heading(
      "Match review",
      `<button class="dataset" data-act="choose">${icon("database")}<span>${esc(data.name)}</span>${icon("chevron-down")}</button>`,
    ) +
    cards() +
    `<section class="panel"><div class="tools"><div class="tabs">${labels.map((l, i) => `<button class="${tab === i ? "active" : ""}" data-act="tab:${i}">${l} <span>${data.pairs.filter((p) => !i || p.status === l).length}</span></button>`).join("")}</div><div class="actions"><label class="search">${icon("search")}<input type="search" placeholder="Search businesses…" aria-label="Search businesses" value="${esc(query)}"></label>${button("filter", "list-filter", "Filters" + (source || min ? " •" : ""))}${button("settings", "sliders-horizontal")}</div></div><div id="results"></div></section><p>${data.demo ? "Fictional sample data · " : ""}${data.model} · ${data.threshold}% match threshold · <button class="plain" data-act="settings">Scoring settings</button></p>`;
  $(".search input").oninput = (e) => {
    query = e.target.value;
    page = 0;
    checked.clear();
    table();
  };
  table();
}
function company(r, i, avatar) {
  let text = r.name || "Unnamed business";
  return `<div class="company">${
    avatar
      ? `<span class="avatar a${i % 6}">${esc(
          text
            .split(/\s+/)
            .slice(0, 2)
            .map((w) => w[0])
            .join("")
            .toUpperCase(),
        )}</span>`
      : ""
  }<div><b title="${esc(text)}">${esc(text)}</b><small title="${esc(r.address)}">${esc(r.address || "No address")}</small></div></div>`;
}
let visible = [];
function table() {
  let ids = data.pairs
    .map((p, i) => i)
    .filter((i) => {
      const p = data.pairs[i],
        a = data.items[p.a],
        b = data.items[p.b];
      return (
        (!tab || p.status === labels[tab]) &&
        (!source || b.source == source) &&
        p.score >= min &&
        (!query ||
          [a, b].some((r) =>
            [r.id, r.name, r.address, r.country]
              .join(" ")
              .toLowerCase()
              .includes(query.toLowerCase()),
          ))
      );
    });
  if (sort)
    ids.sort((a, b) => sort * (data.pairs[b].score - data.pairs[a].score));
  const pages = Math.ceil(ids.length / 8);
  page = Math.max(0, Math.min(page, pages - 1));
  visible = ids.slice(page * 8, page * 8 + 8);
  $("#results").innerHTML =
    (checked.size
      ? `<div class="actions" style="padding:10px 20px;flex-wrap:wrap"><b>${checked.size} selected</b>${button("bulk:1", "check", "Accept")}${button("bulk:3", "x", "Reject")}${button("bulk:0", "undo-2", "Reset")}</div>`
      : "") +
    `<div class="scroll"><table class="queue"><thead><tr><th><input type="checkbox" aria-label="Select page" id="all" ${visible.length && visible.every((i) => checked.has(i)) ? "checked" : ""}></th><th>Reference business</th><th></th><th>Candidate business</th><th>${button("sort", sort === 1 ? "arrow-down" : sort === -1 ? "arrow-up" : "arrow-up-down", "Similarity", "plain")}</th><th>Status</th><th></th></tr></thead><tbody>${visible
      .map((i) => {
        const p = data.pairs[i];
        return `<tr data-i="${i}" class="${checked.has(i) ? "selected" : ""}"><td><input type="checkbox" aria-label="Select pair ${i + 1}" data-check="${i}" ${checked.has(i) ? "checked" : ""}></td><td>${company(data.items[p.a], i, true)}</td><td class="link">${icon("arrow-right")}</td><td>${company(data.items[p.b], i, false)}</td><td><div class="score">${meter(p.score)}${+p.score.toFixed(2)}%</div></td><td>${badge(p.status)}</td><td>${button("detail:" + i, "chevron-right", "", "plain")}</td></tr>`;
      })
      .join(
        "",
      )}</tbody></table></div>${ids.length ? "" : '<div class="empty">No pairs found. Try a different search or filter.</div>'}
 <div class="pagination"><span>Showing ${ids.length ? page * 8 + 1 : 0}–${Math.min(page * 8 + 8, ids.length)} of ${num(ids.length)} pairs</span><div class="actions"><button data-act="page:${page - 1}" aria-label="Previous" ${page ? "" : "disabled"}>${icon("chevron-left")}</button>${Array.from(
   { length: Math.min(5, pages) },
   (_, i) => i + Math.max(0, Math.min(page - 2, pages - 5)),
 )
   .map((i) =>
     button("page:" + i, "", String(i + 1), page === i ? "primary" : ""),
   )
   .join(
     "",
   )}<button data-act="page:${page + 1}" aria-label="Next" ${page + 1 >= pages ? "disabled" : ""}>${icon("chevron-right")}</button></div></div>`;
}
function details(i) {
  const p = data.pairs[i],
    v = p.signals;
  const rivals = data.pairs
    .map((r, j) => [r, j])
    .filter(([r, j]) => r.b === p.b && i !== j);
  show(
    "Pair details",
    `<div class="between">${badge(p.status)}<b>${+p.score.toFixed(2)}% similarity</b></div><p>${p.decision ? "Manual decision" : data.model} · ${data.threshold}% threshold</p>
 ${[p.a, p.b]
   .map((k, j) => {
     const r = data.items[k];
     return `<div class="detail"><small>${j ? "Candidate" : "Reference"} · Source ${r.source} · ${esc(k)}</small><h3>${esc(r.name || "Unnamed business")}</h3><p>${esc(r.address)} · ${esc(r.country)}</p></div>`;
   })
   .join("")}
 <h3>Match signals</h3>${[
   "Business name",
   "Name token order",
   "Name token overlap",
   "Address",
 ]
   .map((x, j) => {
     let n = v[[0, 1, 2, 4][j]];
     return `<div class="between">${x}<div class="score">${meter(100 * n)}${pct(n)}</div></div>`;
   })
   .join("")}
 ${["Postal code", "Building number"].map((x, j) => `<div class="between">${x}<b>${["Different", "Unavailable", "Same"][v[j + 8] + 1]}</b></div>`).join("")}
 <p>Retrieved by ${esc(p.routes.split(",").join(", "))}.</p>
 ${p.shap.length ? "<h3>SHAP contributions · raw model score</h3>" + p.shap.map(([k, v]) => `<div class="between">${k}<b>${v.toFixed(3)}</b></div>`).join("") : ""}
 ${rivals.length ? `<div class="detail"><h3>Other possible owners</h3><p>Accepting this pair reassigns the candidate to this reference.</p>${rivals.map(([r, j]) => `<button class="choice" data-act="detail:${j}">${esc(data.items[r.a].name)} · ${+r.score.toFixed(2)}% · ${r.status}</button>`).join("")}</div>` : ""}
 <div class="actions">${button("set:1:" + i, "check", "Accept", "primary")}${button("set:3:" + i, "x", "Reject")}${button("set:2:" + i, "clock-3", "Review later")}</div>${p.decision ? button("set:0:" + i, "undo-2", "Clear decision", "plain") : ""}`,
    true,
  );
}
function curve(m) {
  const points = m.curves[m.winner];
  return `<h3>Precision and recall by threshold</h3><p>Validation · ${m.winner} · Select a cutoff to inspect the trade-off.</p><input type="range" class="curve" min="0" max="${points.length - 1}" value="${points.findIndex((p) => p.threshold === m.holdout.threshold)}" aria-label="Validation threshold"><div class="curveout"></div>`;
}
function choices() {
  return datasets
    .map(
      (d) =>
        `<button class="choice" data-act="select:${d.id}">${icon(d.id === uid ? "circle-check" : "database")}<div>${esc(d.name)}<small>${num(d.count)} pairs · ${["sample", "benchmark"].includes(d.id) ? "Fictional sample" : "Local import"}</small></div></button>`,
    )
    .join("");
}
async function update(change) {
  data = await api("datasets/" + uid, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...change, version: data.version }),
  });
  checked.clear();
  modal.close();
  render();
  toast("Changes saved locally");
}
async function action(a) {
  const [key, val, i] = a.split(":");
  switch (key) {
    case "close":
      return modal.close();
    case "choose":
      return show("Switch dataset", choices());
    case "select":
      uid = localStorage.pairwise = val;
      reset();
      modal.close();
      await load();
      location.hash = "matches";
      return;
    case "tab":
      tab = +val;
      page = 0;
      checked.clear();
      return render();
    case "sort":
      sort = sort === 1 ? -1 : sort === -1 ? 0 : 1;
      page = 0;
      return table();
    case "page":
      page = +val;
      table();
      $(".panel").scrollIntoView({ block: "start" });
      return;
    case "detail":
      return details(+val);
    case "set":
    case "bulk":
      return update({
        indices: key === "set" ? [+i] : [...checked],
        decision: +val ? labels[val] : "",
      });
    case "filter":
      show(
        "Filter pairs",
        `<label class="field">Candidate source<select id="source"><option value="">All sources</option><option value="2">Source 2</option><option value="3">Source 3</option></select></label>${slider("Minimum similarity", min)}<div class="between">${button("clear", "", "Clear filters")}${button("apply", "", "Apply filters", "primary")}</div>`,
      );
      $("#source").value = source;
      break;
    case "clear":
    case "apply":
      source = key === "clear" ? "" : $("#source").value;
      min = key === "clear" ? 0 : +$("#range").value;
      page = 0;
      checked.clear();
      modal.close();
      return render();
    case "settings":
      show(
        "Scoring settings",
        `<h3>${data.model}</h3><p>${data.model === "Weighted similarity" ? "This score combines name and address similarity, penalizing numeric conflicts and common names. It is not a probability." : "Scores come from your locally trained classifier."}</p>${slider("Match threshold", data.threshold)}<p>Scores below the threshold go to review. The review floor is 80% of the threshold, capped at 70%. Scores under that floor are rejected. Only one reference can own each candidate. Manual decisions take priority.</p><br>${button("save", "", "Save settings", "primary")}`,
      );
      break;
    case "save":
      return update({ threshold: +$("#range").value });
    case "export":
      show(
        "Export results",
        `<p>Download the complete active dataset with saved decisions.</p>${[
          [
            "consolidated",
            "Consolidated CSV",
            "Reference records and unmatched candidates",
          ],
          [
            "pairs",
            "Pair report CSV",
            "Scores, status, decisions and retrieval routes",
          ],
          [
            "matches",
            "Matching results TSV",
            "One row per reference with accepted candidate IDs",
          ],
        ]
          .map(
            ([k, t, d]) =>
              `<a class="choice btn" href="/api/datasets/${uid}/export?kind=${k}" download>${icon("download")}<div>${t}<small>${d}</small></div></a>`,
          )
          .join("")}`,
      );
      return;
    case "import":
      show(
        "Import data",
        `<p>Upload UTF-8 CSV or TSV files with unique IDs across all sources. Up to 3,000 rows per file and 8 MB in total.</p><div class="detail"><b>Required columns</b><p>entity_id, business_name, business_address, country</p></div><form>${["Reference businesses", "Source 2", "Source 3 (optional)"].map((n, i) => `<label class="field">${n}<input type="file" name="files" accept=".csv,.tsv" ${i < 2 ? "required" : ""}></label>`).join("")}<button class="primary">Find matches</button></form>`,
      );
      $("form").onsubmit = async (e) => {
        e.preventDefault();
        let b = $("form button");
        b.disabled = true;
        b.textContent = "Finding matches…";
        const body = new FormData();
        for (let f of document.querySelectorAll("input[type=file]"))
          if (f.files[0]) body.append("files", f.files[0]);
        try {
          const r = await api("datasets", { method: "POST", body });
          await action("select:" + r.id);
        } catch (e) {
          fail(e);
        } finally {
          b.disabled = false;
          b.textContent = "Find matches";
        }
      };
      return;
  }
  if ($("#range"))
    $("#range").oninput = (e) =>
      ($("#value").textContent = e.target.value + "%");
}
function slider(label, value) {
  return `<label class="field">${label} · <b id="value">${value}%</b><input id="range" type="range" min="0" max="100" value="${value}"></label>`;
}
document.addEventListener("click", (e) => {
  if (e.target.type === "checkbox") return;
  const el = e.target.closest("[data-act]"),
    tr = e.target.closest("[data-i]");
  if (el || tr)
    action(el ? el.dataset.act : "detail:" + tr.dataset.i).catch(fail);
});
document.addEventListener("change", (e) => {
  if (e.target.type === "checkbox") {
    for (const i of e.target.id === "all" ? visible : [+e.target.dataset.check])
      e.target.checked ? checked.add(i) : checked.delete(i);
    table();
  }
});
window.onhashchange = () => {
  modal.close();
  reset();
  if (data) render();
};
async function analytics() {
  main.innerHTML = "<h1>Analytics</h1>";
  const { audit, benchmark, production } = await api("analytics");
  if (location.hash !== "#analytics") return;
  const decisions = data.pairs.filter((p) => p.decision).length;
  const owners = new Set(
    data.pairs.filter((p) => p.status === "Matched").map((p) => p.a),
  );
  main.innerHTML +=
    `<p>${esc(data.name)} · ${decisions} manual decisions · ${owners.size} references with matches</p>` +
    cards() +
    [production, benchmark]
      .map((m, i) =>
        !m
          ? ""
          : `<section class="card"><h2>${i ? "Synthetic benchmark" : "Production model"} · ${m.winner}</h2><p>${i ? "Generated records only. These results do not measure performance on the original challenge." : "Held out from the labeled training set."} ${num(m.holdout.entities)} holdout references.</p><br>${[
              ["Macro F0.5", "macro_f05"],
              ["Pair precision", "precision"],
              ["Pair recall", "recall"],
              ["Blocking recall", "blocking_recall"],
            ]
              .map(
                ([l, k]) =>
                  `<div class="between">${l}<b>${pct(m.holdout[k])}</b></div>${meter(100 * m.holdout[k])}`,
              )
              .join(
                "",
              )}<h3>Validation comparison</h3><table><tr><th>Classifier</th><th>Threshold</th><th>Macro F0.5</th><th>Precision</th><th>Recall</th></tr>${Object.entries(
              m.validation,
            )
              .map(
                ([k, r]) =>
                  `<tr><td>${k}</td>${["threshold", "macro_f05", "precision", "recall"].map((key) => "<td>" + pct(r[key]) + "</td>").join("")}</tr>`,
              )
              .join("")}</table><br>${curve(m)}</section>`,
      )
      .join("") +
    (audit
      ? `<section class="card"><h2>Original submission audit</h2><p>${num(audit.submission.conflicts)} candidates had multiple owners. The most frequently reused candidate had ${audit.submission.owners} owners. Counts below simulate keeping the highest score per candidate. Test labels are unavailable.</p><table><tr><th>Cutoff</th><th>Original links</th><th>Unique links</th><th>References covered</th></tr>${audit.thresholds.map((t) => `<tr><td>${pct(t.threshold)}</td><td>${num(t.original)}</td><td>${num(t.unique)}</td><td>${num(t.entities)}</td></tr>`).join("")}</table></section>`
      : "");
  document.querySelectorAll(".curve").forEach((el, i) => {
    const m = [production, benchmark].filter(Boolean)[i];
    el.oninput = () => {
      const r = m.curves[m.winner][+el.value];
      el.nextElementSibling.innerHTML = `<p>Cutoff <b>${pct(r.threshold)}</b> · Precision <b>${pct(r.precision)}</b> · Recall <b>${pct(r.recall)}</b> · Macro F0.5 <b>${pct(r.macro_f05)}</b></p>`;
    };
    el.oninput();
  });
}
load().catch((e) => {
  main.textContent = e.message;
});
