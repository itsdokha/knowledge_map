"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { RESULTS, TYPES } from "@/lib/states";
import StateBadge, { StateIcon } from "./StateBadge";

function Related({ title, items, onSelect, empty }) {
  return (
    <div className="related">
      <h4>{title}</h4>
      {items.length === 0 ? (
        <p className="muted small">{empty}</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <button className="chip" onClick={() => onSelect(item.id)}>
                <StateIcon state={item.state} size={18} /> {item.title}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function ElementCard({ elementId, onSelect, onClose, version }) {
  const [card, setCard] = useState(null);

  useEffect(() => {
    setCard(null);
    api(`/elements/${elementId}`).then(setCard).catch(() => setCard(false));
  }, [elementId, version]);

  if (card === null) return <div className="card side-card"><p className="muted">Загрузка…</p></div>;
  if (card === false) return <div className="card side-card"><p className="error">Не удалось загрузить элемент</p></div>;

  return (
    <div className="card side-card element-card">
      <div className="card-head">
        <p className="eyebrow">{TYPES[card.type]}{card.parent ? ` · ${card.parent.title}` : ""}</p>
        <button className="link-button" onClick={onClose} aria-label="Закрыть карточку">Закрыть</button>
      </div>
      <h3>{card.title}</h3>
      <StateBadge state={card.state} />
      {card.description && <p className="muted">{card.description}</p>}

      <div className="rule">
        <h4>Почему такое состояние</h4>
        <p>{card.rule}</p>
        <p className="muted small">Учитываются последние 5 попыток: не менее 3 попыток и 80% верных дают «освоено», меньше 50% при 2 и более попытках дают «слабое место».</p>
      </div>

      {card.attempts.length > 0 && (
        <div className="attempts">
          <h4>Учтённые попытки</h4>
          <ul>
            {card.attempts.map((a) => {
              const r = RESULTS[a.result] || { icon: "…", color: "var(--muted)", label: "на проверке" };
              return (
                <li key={a.id}>
                  <span style={{ color: r.color }} aria-label={r.label}>{r.icon}</span> {a.task}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <Related title="Пререквизиты" items={card.prerequisites} onSelect={onSelect} empty="Не требует других элементов" />
      <Related title="Зависят от этого элемента" items={card.dependents} onSelect={onSelect} empty="Других зависимых нет" />

      {card.hasTasks && <Link className="button primary block" href={`/practice/${card.id}`}>Решить задание по элементу</Link>}
    </div>
  );
}
