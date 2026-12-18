"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/user";

export default function SectionsPage() {
  const user = useRequireUser();
  const [courses, setCourses] = useState([]);
  const [courseId, setCourseId] = useState("");
  const [sections, setSections] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    let active = true;
    api("/courses").then((items) => {
      if (active) {
        setCourses(items);
        setCourseId(items[0]?.id || "");
      }
    }).catch((e) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [user]);

  useEffect(() => {
    if (!courseId) return;
    let active = true;
    setSections(null);
    api(`/courses/${courseId}/sections`)
      .then((items) => { if (active) setSections(items); })
      .catch((e) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [courseId]);

  if (error) return <p className="error center-pad">{error}</p>;
  if (!sections) return <p className="muted center-pad">Загрузка…</p>;

  return (
    <div className="page">
      {courses.length > 1 ? (
        <label className="course-picker">Курс
          <select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            {courses.map((course) => <option key={course.id} value={course.id}>{course.title}</option>)}
          </select>
        </label>
      ) : <p className="eyebrow">{courses[0]?.title}</p>}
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
              {s.diagnosticReady ? (
                <Link className="button primary" href={`/diagnostic/${s.id}`}>
                  {s.studied ? "Пройти диагностику снова" : "Пройти диагностику"}
                </Link>
              ) : <span className="muted small">Для диагностики нужны 10 заданий и покрытие каждой темы</span>}
              <Link className="button" href={`/map?course=${courseId}&section=${s.id}`}>Открыть карту</Link>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
