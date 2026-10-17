import { STATES } from "@/lib/states";

export function StateIcon({ state, size = 22 }) {
  const meta = STATES[state] || STATES.not_studied;
  return (
    <span className="state-icon" style={{ background: meta.color, width: size, height: size, fontSize: size * 0.6 }} aria-hidden>
      {meta.icon}
    </span>
  );
}

export default function StateBadge({ state }) {
  const meta = STATES[state] || STATES.not_studied;
  return (
    <span className="state-badge" style={{ color: meta.color, borderColor: meta.color }}>
      <span aria-hidden>{meta.icon}</span> {meta.label}
    </span>
  );
}
