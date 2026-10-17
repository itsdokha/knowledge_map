// Состояния различимы без цвета: у каждого свой значок (NFR-5).
export const STATES = {
  mastered: { label: "Освоено", icon: "✓", color: "var(--mastered)" },
  partially_mastered: { label: "Частично освоено", icon: "½", color: "var(--partial)" },
  weak: { label: "Слабое место", icon: "!", color: "var(--weak)" },
  not_studied: { label: "Не изучено", icon: "○", color: "var(--not-studied)" },
};

export const TYPES = {
  section: "Раздел",
  topic: "Тема",
  concept: "Понятие",
  knowledge: "Знание",
  ability: "Умение",
  skill: "Навык",
};

export const RESULTS = {
  correct: { label: "Верно", icon: "✓", color: "var(--mastered)" },
  partial: { label: "Частично", icon: "½", color: "var(--partial)" },
  incorrect: { label: "Неверно", icon: "✕", color: "var(--weak)" },
};
