import { useMemo, useState } from "react";
import { DATA, SRC, STATUS, NODE, PARTIES } from "./Data.js";
import { Tag, Select, SECTORS } from "./Shared.jsx";
import Classification from "./Classification.jsx";
import Analytics from "./Analytics.jsx";


/* ---------- Tab 1: promises + truth chain ---------- */
function Chain({ promise }) {
  return (
    <div className="chain">
      {promise.ev.map(([type, text, src], i) => (
        <div key={i} className="node" style={{ "--c": NODE[type].color }}>
          <b>{NODE[type].label}</b>
          {text}{" "}
          <a href={SRC[src][1]} target="_blank" rel="noopener noreferrer">{SRC[src][0]}</a>
        </div>
      ))}
      <div className="node" style={{ "--c": STATUS[promise.status].color }}>
        <b>Verdict</b>
        {STATUS[promise.status].label}
      </div>
    </div>
  );
}

function PromiseCard({ p }) {
  return (
    <div className="card">
      <div className="row">
        <Tag party={p.party}>{p.party} {p.year}</Tag>
        <Tag>{p.sector}</Tag>
        <Tag status={p.status}>{STATUS[p.status].label}</Tag>
      </div>
      <h2 style={{ marginTop: 8 }}>{p.title}</h2>
      <div className="bar">
        <i style={{ width: `${p.prog ?? 0}%`, background: STATUS[p.status].color }} />
      </div>
      <div className="note">
        {p.prog == null ? "Progress: evidence pending (not estimated)" : `Progress: ${p.prog}% (per reported source)`}
      </div>
      <Chain promise={p} />
    </div>
  );
}

function Tracker({ filters, setFilter }) {
  const list = DATA.filter(
    (d) =>
      (filters.party === "All" || d.party === filters.party) &&
      (filters.sector === "All" || d.sector === filters.sector) &&
      (filters.status === "All" || d.status === filters.status)
  );
  return (
    <>
      <div className="filters">
        <Select value={filters.party} onChange={(v) => setFilter("party", v)}
          options={[["All", "All parties"], ...PARTIES.map((p) => [p.key, p.label])]} />
        <Select value={filters.sector} onChange={(v) => setFilter("sector", v)}
          options={[["All", "All sectors"], ...SECTORS.map((s) => [s, s])]} />
        <Select value={filters.status} onChange={(v) => setFilter("status", v)}
          options={[["All", "All statuses"], ...Object.entries(STATUS).map(([k, v]) => [k, v.label])]} />
      </div>
      {list.length ? <div className="promise-grid">{list.map((p) => <PromiseCard key={p.id} p={p} />)}</div> : <div className="card">No promises match these filters.</div>}
    </>
  );
}

/* ---------- App shell ---------- */
const TABS = [
  ["tracker", "Promises & evidence", "⛓"],
  ["classify", "Classification", "🗂️"],
  ["analytics", "Analytics", "📊"],
];

export default function Interface() {
  const [tab, setTab] = useState("tracker");
  const [filters, setFilters] = useState({ party: "All", sector: "All", status: "All" });
  const setFilter = (k, v) => setFilters((f) => ({ ...f, [k]: v }));

  return (
    <div className="shell">
      <aside className="side">
        <h1>⛓ Truth Chain</h1>
        <div className="sub">Kerala manifesto verification: LDF 2021 and UDF 2026 only. Every status links to its evidence.</div>
        <nav className="tabs">
          {TABS.map(([k, l, ic]) => (
            <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
              <span className="nav-ic">{ic}</span>{l}
            </button>
          ))}
        </nav>
        <div className="side-foot note">
          <span className="legend"><span className="swatch" style={{ background: "var(--ldf)" }} /> LDF 2021</span><br />
          <span className="legend"><span className="swatch" style={{ background: "var(--udf)" }} /> UDF 2026</span>
        </div>
      </aside>
      <main className="content">
        {tab === "tracker" && <Tracker filters={filters} setFilter={setFilter} />}
        {tab === "classify" && <Classification filters={filters} setFilter={setFilter} />}
        {tab === "analytics" && <Analytics />}
        <p className="note">
          Method: "Reported" means a government or news source says it was done; it is not independently audited.
          "Evidence pending" means no verified source has been added yet, so progress is left blank rather than guessed.
          Seed data is partial. Extend DATA in src/data.js.
        </p>
      </main>
    </div>
  );
}