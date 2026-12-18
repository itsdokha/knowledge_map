"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import TaskView from "@/components/TaskView";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/user";

export default function DiagnosticPage({ params }) {
  const user = useRequireUser();
  const router = useRouter();
  const [diagnostic, setDiagnostic] = useState(null);
  const [index, setIndex] = useState(0);
  const [error, setError] = useState("");
  const started = useRef(false);

  useEffect(() => {
    if (!user || started.current) return;
    started.current = true;
    api("/diagnostics", { method: "POST", body: { sectionId: params.sectionId } })
      .then(setDiagnostic)
      .catch((e) => setError(e.message));
  }, [user, params.sectionId]);

  async function finish() {
    await api(`/diagnostics/${diagnostic.id}/finish`, { method: "POST" });
    router.push(`/map?course=${diagnostic.courseId}&section=${diagnostic.sectionId}`);
  }

  if (error) return <p className="error center-pad">{error}</p>;
  if (!diagnostic) return <p className="muted center-pad">Подбираем задания…</p>;

  const total = diagnostic.tasks.length;
  const task = diagnostic.tasks[index];
  const last = index === total - 1;

  return (
    <div className="page narrow">
      <p className="eyebrow">Диагностика · {diagnostic.sectionTitle}</p>
      <div className="steps">
        <span>Задание {index + 1} из {total}</span>
        <div className="progress"><span style={{ width: `${(100 * index) / total}%` }} /></div>
      </div>
      <div className="card">
        <TaskView key={task.id} task={task} nextLabel={last ? "Завершить и открыть карту" : "Следующее задание"}
          onNext={last ? finish : () => setIndex(index + 1)} />
      </div>
    </div>
  );
}
