"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import CourseGraph from "@/components/CourseGraph";
import ElementCard from "@/components/ElementCard";
import { StateIcon } from "@/components/StateBadge";
import { api } from "@/lib/api";
import { STATES } from "@/lib/states";
import { useRequireUser } from "@/lib/user";

function MapView() {
  const user = useRequireUser();
  const router = useRouter();
  const params = useSearchParams();
  const sectionId = params.get("section") || "";
  const [course, setCourse] = useState(null);
  const [sections, setSections] = useState([]);
  const [map, setMap] = useState(null);
  const [selected, setSelected] = useState(params.get("element"));
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    api("/courses").then(async (courses) => {
      const c = courses[0];
      setCourse(c);
      setSections(await api(`/courses/${c.id}/sections`));
    }).catch((e) => setError(e.message));
  }, [user]);

  useEffect(() => {
    if (!course) return;
    setMap(null);
    const query = sectionId ? `?sectionId=${sectionId}` : "";
    api(`/courses/${course.id}/map${query}`).then(setMap).catch((e) => setError(e.message));
  }, [course, sectionId]);

  const byId = useMemo(() => Object.fromEntries((map?.elements || []).map((e) => [e.id, e])), [map]);
  const counts = useMemo(() => {
    const c = { mastered: 0, partially_mastered: 0, weak: 0, not_studied: 0 };
    (map?.elements || []).filter((e) => e.hasTasks).forEach((e) => { c[e.state] += 1; });
    return c;
  }, [map]);

  if (error) return <p className="error center-pad">{error}</p>;
  if (!map) return <p className="muted center-pad">Строим карту…</p>;

  const next = map.nextStep;
  const nextEl = next && byId[next.elementId];

  return (
    <div className="map-page">
      <div className="map-toolbar">
        <div className="tabs" role="tablist">
          <button className={!sectionId ? "on" : ""} onClick={() => router.push("/map")}>Весь курс</button>
          {sections.map((s) => (
            <button key={s.id} className={sectionId === s.id ? "on" : ""} onClick={() => router.push(`/map?section=${s.id}`)}>
              {s.title}
            </button>
          ))}
        </div>
        <ul className="legend">
          {Object.entries(STATES).map(([key, meta]) => (
            <li key={key}><StateIcon state={key} size={18} /> {meta.label} <b>{counts[key]}</b></li>
          ))}
        </ul>
      </div>

      <div className="map-body">
        <div className="graph">
          <CourseGraph elements={map.elements} dependencies={map.dependencies} selectedId={selected}
            nextId={next?.elementId} onSelect={setSelected} />
        </div>

        <aside className="side">
          {next && nextEl ? (
            <div className="card side-card next-step">
              <p className="eyebrow">Следующий шаг</p>
              <h3>
                <button className="link-title" onClick={() => setSelected(nextEl.id)}>{nextEl.title}</button>
              </h3>
              <p>{next.reason}</p>
              <Link className="button primary block" href={`/practice/${next.elementId}?from=rec`}>Начать</Link>
            </div>
          ) : (
            <div className="card side-card next-step">
              <p className="eyebrow">Следующий шаг</p>
              <p>Все элементы этой части курса освоены.</p>
            </div>
          )}

          {selected ? (
            <ElementCard elementId={selected} onSelect={setSelected} onClose={() => setSelected(null)} version={map} />
          ) : (
            <p className="muted small hint">Нажмите на элемент карты, чтобы увидеть, почему у него такое состояние и от чего он зависит.</p>
          )}
        </aside>
      </div>
    </div>
  );
}

export default function MapPage() {
  return (
    <Suspense fallback={<p className="muted center-pad">Загрузка…</p>}>
      <MapView />
    </Suspense>
  );
}
