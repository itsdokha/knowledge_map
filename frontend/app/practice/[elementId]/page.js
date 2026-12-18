"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import TaskView from "@/components/TaskView";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/user";

function Practice({ elementId }) {
  const user = useRequireUser();
  const fromRecommendation = useSearchParams().get("from") === "rec";
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const firstLoad = useRef(true);

  const load = useCallback(() => {
    const source = firstLoad.current && fromRecommendation ? "?source=recommendation" : "";
    firstLoad.current = false;
    setData(null);
    setRound((r) => r + 1);
    api(`/elements/${elementId}/task${source}`).then(setData).catch((e) => setError(e.message));
  }, [elementId, fromRecommendation]);

  useEffect(() => {
    if (user && firstLoad.current) load();
  }, [user, load]);

  if (error) return <p className="error center-pad">{error}</p>;
  if (!data) return <p className="muted center-pad">Загрузка…</p>;

  return (
    <div className="page narrow">
      <p className="eyebrow">{fromRecommendation ? "Следующий шаг" : "Практика"}</p>
      <h1>{data.element.title}</h1>
      <div className="card">
        <TaskView key={`${data.task.id}-${round}`} task={data.task} nextLabel="Ещё задание" onNext={load}>
          <Link className="button" href={`/map?course=${data.element.courseId}&element=${elementId}`}>Вернуться к карте</Link>
        </TaskView>
      </div>
    </div>
  );
}

export default function PracticePage({ params }) {
  return (
    <Suspense fallback={<p className="muted center-pad">Загрузка…</p>}>
      <Practice elementId={params.elementId} />
    </Suspense>
  );
}
