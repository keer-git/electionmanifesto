import { DATA, STATUS, NODE, PARTIES } from "./Data.js";
import { Tag, SECTORS, metaOf, count } from "./Shared.jsx";

const pc = (k) => `var(--${k.toLowerCase()})`;
const ticksFor = (mx) => { const step = mx > 8 ? 2 : 1; const t = []; for (let i = 0; i <= mx; i += step) t.push(i); return t; };

function Kpis() {
  const n = DATA.length;
  const items = [
    ["📋", "Promises tracked", n, "var(--tx)"],
    ["✅", "Reported implemented", count(DATA, (d) => d.status === "implemented"), STATUS.implemented.color],
    ["⚠️", "Disputed", count(DATA, (d) => d.status === "disputed"), STATUS.disputed.color],
    ["🔎", "Evidence pending", count(DATA, (d) => d.status === "unverified"), STATUS.unverified.color],
  ];
  return (
    <div className="kpis">
      {items.map(([ic, label, v, c]) => (
        <div className="kpi" key={label}>
          <span className="kpi-ic">{ic}</span>
          <div><div className="kpi-v" style={{ color: c }}>{v}</div><div className="note">{label}</div></div>
        </div>
      ))}
    </div>
  );
}

function Donut({ party }) {
  const a = DATA.filter((d) => d.party === party.key);
  const n = a.length, C = 2 * Math.PI * 40;
  let off = 0;
  return (
    <div className="card">
      <h2><Tag party={party.key}>{party.label}</Tag> promise status</h2>
      <div className="row" style={{ gap: 18 }}>
        <svg viewBox="0 0 120 120" width="150" role="img" aria-label={`${party.key} status donut`}>
          <circle r="40" cx="60" cy="60" fill="none" style={{ stroke: "var(--bd)" }} strokeWidth="18" />
          {Object.entries(STATUS).map(([k, v]) => {
            const c = count(a, (d) => d.status === k), len = (c / n) * C;
            const el = c ? <circle key={k} r="40" cx="60" cy="60" fill="none" stroke={v.color} strokeWidth="18"
              strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-off} transform="rotate(-90 60 60)" /> : null;
            off += len; return el;
          })}
          <text x="60" y="62" textAnchor="middle" className="big">{n}</text>
          <text x="60" y="76" textAnchor="middle" className="lbl-s">promises</text>
        </svg>
        <div>
          {Object.entries(STATUS).map(([k, v]) => {
            const c = count(a, (d) => d.status === k);
            return <div key={k} className="note legend"><span className="swatch" style={{ background: v.color }} />{v.label}: <b>{c}</b> ({Math.round((c / n) * 100)}%)</div>;
          })}
        </div>
      </div>
    </div>
  );
}

function SectorBars() {
  const rows = SECTORS.map((s) => ({ s, v: PARTIES.map((p) => count(DATA, (d) => d.sector === s && d.party === p.key)) }));
  const mx = Math.max(...rows.flatMap((r) => r.v));
  const W = 680, L = 170, R = 30, sc = (W - L - R) / mx, rh = 40, T = 10, H = T + rows.length * rh + 46;
  return (
    <div className="card">
      <h2>Promises per sector, by party</h2>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Promises per sector by party">
        {ticksFor(mx).map((t) => (
          <g key={t}>
            <line x1={L + t * sc} x2={L + t * sc} y1={T} y2={T + rows.length * rh} className="grid-l" />
            <text x={L + t * sc} y={T + rows.length * rh + 14} textAnchor="middle" className="lbl-s">{t}</text>
          </g>
        ))}
        {rows.map((r, i) => {
          const y = T + i * rh + 6;
          return (
            <g key={r.s}>
              <text x={L - 10} y={y + 17} textAnchor="end" className="lbl">{metaOf(r.s).icon} {r.s}</text>
              {PARTIES.map((p, j) => (
                <g key={p.key}>
                  <rect x={L} y={y + j * 14} width={Math.max(r.v[j] * sc, 0)} height="11" rx="3" style={{ fill: pc(p.key) }} />
                  {r.v[j] > 0 && <text x={L + r.v[j] * sc + 6} y={y + j * 14 + 10} className="lbl-s">{r.v[j]}</text>}
                </g>
              ))}
            </g>
          );
        })}
        <text x={L + (W - L - R) / 2} y={H - 22} textAnchor="middle" className="lbl-s">Number of promises</text>
        {PARTIES.map((p, j) => (
          <g key={p.key}>
            <rect x={L + j * 100} y={H - 14} width="10" height="10" rx="2" style={{ fill: pc(p.key) }} />
            <text x={L + j * 100 + 15} y={H - 5} className="lbl-s">{p.label}</text>
          </g>
        ))}
      </svg>
    </div>
  );
}

function Coverage() {
  const metrics = [
    ["Tracked", () => true],
    ["Has progress %", (d) => d.prog != null],
    ["Disputed", (d) => d.status === "disputed"],
    ["Evidence pending", (d) => d.status === "unverified"],
  ];
  const vals = metrics.map(([, fn]) => PARTIES.map((p) => count(DATA, (d) => d.party === p.key && fn(d))));
  const mx = Math.max(...vals.flat());
  const W = 680, H = 280, L = 44, B = 50, T = 16, ph = H - B - T, bw = 34, gw = (W - L - 10) / metrics.length;
  const y = (v) => T + ph - (v / mx) * ph;
  return (
    <div className="card">
      <h2>Evidence coverage, by party</h2>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Evidence coverage by party">
        {ticksFor(mx).map((t) => (
          <g key={t}>
            <line x1={L} x2={W - 10} y1={y(t)} y2={y(t)} className="grid-l" />
            <text x={L - 8} y={y(t) + 4} textAnchor="end" className="lbl-s">{t}</text>
          </g>
        ))}
        <text transform={`translate(12 ${T + ph / 2}) rotate(-90)`} textAnchor="middle" className="lbl-s">Promises</text>
        {metrics.map(([label], i) => {
          const cx = L + i * gw + gw / 2;
          return (
            <g key={label}>
              {PARTIES.map((p, j) => {
                const x = cx - bw - 2 + j * (bw + 4), v = vals[i][j];
                return (
                  <g key={p.key}>
                    <rect x={x} y={y(v)} width={bw} height={T + ph - y(v)} rx="4" style={{ fill: pc(p.key) }} />
                    <text x={x + bw / 2} y={y(v) - 5} textAnchor="middle" className="lbl">{v}</text>
                  </g>
                );
              })}
              <text x={cx} y={T + ph + 20} textAnchor="middle" className="lbl">{label}</text>
            </g>
          );
        })}
        {PARTIES.map((p, j) => (
          <g key={p.key}>
            <rect x={L + j * 100} y={H - 14} width="10" height="10" rx="2" style={{ fill: pc(p.key) }} />
            <text x={L + j * 100 + 15} y={H - 5} className="lbl-s">{p.label}</text>
          </g>
        ))}
      </svg>
    </div>
  );
}

function ChainMix() {
  const W = 680, L = 80, bh = 34;
  const types = Object.keys(NODE);
  return (
    <div className="card">
      <h2>What the evidence chains contain</h2>
      <svg viewBox={`0 0 ${W} 150`} width="100%" role="img" aria-label="Evidence chain composition by party">
        {PARTIES.map((p, j) => {
          const all = DATA.filter((d) => d.party === p.key).flatMap((d) => d.ev);
          const tot = all.length; let x = L;
          return (
            <g key={p.key}>
              <text x={L - 10} y={30 + j * 50} textAnchor="end" className="lbl">{p.key}</text>
              {types.map((t) => {
                const c = all.filter((e) => e[0] === t).length, w = (c / tot) * (W - L - 10);
                const el = c ? (
                  <g key={t}>
                    <rect x={x} y={10 + j * 50} width={w} height={bh} style={{ fill: NODE[t].color }} />
                    {w > 22 && <text x={x + w / 2} y={32 + j * 50} textAnchor="middle" className="lbl on-fill">{c}</text>}
                  </g>
                ) : null;
                x += w; return el;
              })}
            </g>
          );
        })}
        {types.map((t, i) => (
          <g key={t}>
            <rect x={L + i * 150} y="118" width="10" height="10" rx="2" style={{ fill: NODE[t].color }} />
            <text x={L + i * 150 + 15} y="127" className="lbl-s">{NODE[t].label}</text>
          </g>
        ))}
      </svg>
      <div className="note">Counts of linked steps in each party's chains. A chain with only promises and no evidence is unverified.</div>
    </div>
  );
}

export default function Analytics() {
  return (
    <>
      <Kpis />
      <div className="grid">{PARTIES.map((p) => <Donut key={p.key} party={p} />)}</div>
      <div className="two">
        <SectorBars />
        <Coverage />
      </div>
      <ChainMix />
    </>
  );
}