import { useEffect, useRef, useState } from "react";
import { DATA, STATUS, PARTIES } from "./Data.js";
import { Tag, Select, SECTORS, metaOf, count } from "./Shared.jsx";

export default function Classification({ filters, setFilter }) {
  const [open, setOpen] = useState(null);
  const panel = useRef(null);
  useEffect(() => {
    if (open && panel.current) panel.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [open]);
  const list = DATA.filter(
    (d) =>
      (filters.party === "All" || d.party === filters.party) &&
      (filters.status === "All" || d.status === filters.status)
  );
  const groups = SECTORS.map((s) => ({
    sector: s,
    items: list.filter((d) => d.sector === s).sort((a, b) => a.party.localeCompare(b.party)),
  })).filter((g) => g.items.length);
  const active = groups.find((g) => g.sector === open);

  return (
    <>
      <div className="filters">
        <Select value={filters.party} onChange={(v) => setFilter("party", v)}
          options={[["All", "All parties"], ...PARTIES.map((p) => [p.key, p.label])]} />
        <Select value={filters.status} onChange={(v) => setFilter("status", v)}
          options={[["All", "All statuses"], ...Object.entries(STATUS).map(([k, v]) => [k, v.label])]} />
      </div>

      <div className="sector-grid">
        {groups.map((g) => {
          const m = metaOf(g.sector);
          const n = g.items.length;
          const per = Object.fromEntries(PARTIES.map((p) => [p.key, count(g.items, (d) => d.party === p.key)]));
          return (
            <button key={g.sector} style={{ "--h": m.hue }}
              className={`sector-box${open === g.sector ? " open" : ""}`}
              onClick={() => setOpen(open === g.sector ? null : g.sector)}>
              <div className="sb-head">
                <span className="sb-icon">{m.icon}</span>
                <span className="sb-count">{n}</span>
              </div>
              <div className="sb-name">{g.sector}</div>
              <div className="split" aria-hidden="true">
                {PARTIES.map((p) => per[p.key] ? (
                  <i key={p.key} style={{ width: `${(per[p.key] / n) * 100}%`, background: `var(--${p.key.toLowerCase()})` }} />
                ) : null)}
              </div>
              <div className="row">
                {PARTIES.map((p) => <Tag key={p.key} party={p.key}>{p.key} {per[p.key]}</Tag>)}
              </div>
              <div className="dots" title="Status of each promise">
                {g.items.map((d) => <span key={d.id} className="dot" style={{ background: STATUS[d.status].color }} />)}
              </div>
            </button>
          );
        })}
      </div>
      {!groups.length && <div className="card">No promises match these filters.</div>}

      {active && (
        <div className="detail" ref={panel} style={{ "--h": metaOf(active.sector).hue }}>
          <h2><span className="sb-icon sm">{metaOf(active.sector).icon}</span> {active.sector}</h2>
          {active.items.map((d) => (
            <div key={d.id} className="item">
              <div className="row">
                <Tag party={d.party}>{d.party} {d.year}</Tag>
                <Tag status={d.status}>{STATUS[d.status].label}</Tag>
                <span className="note">{d.prog == null ? "progress pending" : `${d.prog}%`}</span>
              </div>
              <div>{d.title}</div>
            </div>
          ))}
        </div>
      )}
      {!active && groups.length > 0 && <p className="note">Click any box above to see its promises.</p>}
    </>
  );
}