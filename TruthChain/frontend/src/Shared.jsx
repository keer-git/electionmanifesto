import { DATA } from "./Data.js";

export const SECTORS = [...new Set(DATA.map((d) => d.sector))].sort();
export const count = (arr, fn) => arr.filter(fn).length;

// Icon + accent hue for each sector box. Unknown sectors fall back to "default".
export const SECTOR_META = {
  "Social welfare": { icon: "🤝", hue: 340 },
  Employment: { icon: "💼", hue: 215 },
  Energy: { icon: "⚡", hue: 45 },
  "Coastal & fisheries": { icon: "🌊", hue: 195 },
  "Women & gender": { icon: "👩", hue: 290 },
  Housing: { icon: "🏠", hue: 25 },
  Governance: { icon: "🏛️", hue: 250 },
  Transport: { icon: "🚌", hue: 160 },
  Health: { icon: "🩺", hue: 5 },
  Education: { icon: "🎓", hue: 230 },
  Agriculture: { icon: "🌾", hue: 95 },
  default: { icon: "📌", hue: 200 },
};
export const metaOf = (s) => SECTOR_META[s] || SECTOR_META.default;

export function Tag({ party, status, children }) {
  const cls = ["tag", party, status && `s-${status}`].filter(Boolean).join(" ");
  return <span className={cls}>{children}</span>;
}

export function Select({ value, onChange, options }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map(([v, l]) => (
        <option key={v} value={v}>{l}</option>
      ))}
    </select>
  );
}