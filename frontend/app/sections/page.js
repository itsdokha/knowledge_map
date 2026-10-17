"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/user";

export default function SectionsPage() {
  const user = useRequireUser();
  const [course, setCourse] = useState(null);
  const [sections, setSections] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    api("/courses")
      .then(async (courses) => {
        const c = courses[0];
        setCourse(c);
        setSections(await api(`/courses/${c.id}/sections`));
      })
      .catch((e) => setError(e.message));
  }, [user]);

  if (error) return <p className="error center-pad">{error}</p>;
  if (!sections) return <p className="muted center-pad">Загрузка…</p>;

  return (
    <div className="page">
      <p className="eyebrow">{course.title}</p>
      <h1>Выберите раздел</h1>
      <p className="lead">
        Диагностика из 10–15 заданий покрывает все темы раздела. После неё вы увидите карту с состоянием каждой темы
        и рекомендацию, с чего продолжить.
      </p>
      <div className="section-grid">
        {sections.map((s) => (
          <article key={s.id} className="card section-card">
            <h2>{s.title}</h2>
            <p className="muted">{s.description}</p>
            <p className="section-meta">
              {s.topics} тем · освоено {s.mastered} из {s.total}
            </p>
            <div className="progress"><span style={{ width: `${s.total ? (100 * s.mastered) / s.total : 0}%` }} /></div>
            <div className="row">
              <Link className="button primary" href={`/diagnostic/${s.id}`}>
                {s.studied ? "Пройти диагностику снова" : "Пройти диагностику"}
              </Link>
              <Link className="button" href={`/map?section=${s.id}`}>Открыть карту</Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
