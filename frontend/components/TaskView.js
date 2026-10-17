"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { RESULTS } from "@/lib/states";

function parseNumber(raw) {
  const text = raw.trim().replace(",", ".").replace(/\s/g, "");
  const frac = text.match(/^(-?\d+(?:\.\d+)?)\/(\d+(?:\.\d+)?)$/);
  if (frac) return Number(frac[1]) / Number(frac[2]);
  return text === "" ? NaN : Number(text);
}

export default function TaskView({ task, nextLabel = "Дальше", onNext, children }) {
  const [choice, setChoice] = useState("");
  const [numeric, setNumeric] = useState("");
  const [attempt, setAttempt] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // Один ключ на задание: повторная отправка после сбоя сети не создаст вторую попытку.
  const idempotencyKey = useMemo(() => crypto.randomUUID(), [task.id]);

  useEffect(() => {
    if (attempt?.status !== "pending") return;
    const timer = setInterval(async () => {
      const fresh = await api(`/attempts/${attempt.id}`).catch(() => null);
      if (fresh && fresh.status !== "pending") setAttempt(fresh);
    }, 2000);
    return () => clearInterval(timer);
  }, [attempt]);

  async function submit(e) {
    e.preventDefault();
    setError("");
    let answer;
    if (task.type === "choice") {
      if (!choice) return setError("Выберите вариант ответа");
      answer = { type: "choice", optionId: choice };
    } else {
      const value = parseNumber(numeric);
      if (Number.isNaN(value)) return setError("Введите число, например 0,25 или 1/4");
      answer = { type: "numeric", value };
    }
    setBusy(true);
    try {
      setAttempt(await api("/attempts", { method: "POST", body: { taskId: task.id, answer }, headers: { "Idempotency-Key": idempotencyKey } }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const done = attempt && attempt.status === "checked";
  const result = done ? RESULTS[attempt.result] : null;

  return (
    <form className="task" onSubmit={submit}>
      <p className="task-text">{task.text}</p>

      {task.type === "choice" ? (
        <div className="options">
          {task.options.map((o) => (
            <label key={o.id} className={`option ${choice === o.id ? "picked" : ""}`}>
              <input type="radio" name="option" value={o.id} checked={choice === o.id} disabled={!!attempt}
                onChange={() => setChoice(o.id)} />
              {o.text}
            </label>
          ))}
        </div>
      ) : (
        <label className="numeric">
          Ответ
          <input inputMode="decimal" value={numeric} disabled={!!attempt} onChange={(e) => setNumeric(e.target.value)}
            placeholder="например, 0,25" autoFocus />
          {task.hint && <small className="muted">{task.hint}</small>}
        </label>
      )}

      {error && <p className="error">{error}</p>}

      {!attempt && <button className="primary" disabled={busy}>Проверить</button>}

      {attempt?.status === "pending" && <p className="pending">Ответ на проверке. Результат появится здесь автоматически.</p>}

      {done && (
        <div className="result" style={{ borderColor: result.color }}>
          <p className="result-title" style={{ color: result.color }}>
            <span aria-hidden>{result.icon}</span> {result.label}
          </p>
          {attempt.explanation && <p>{attempt.explanation}</p>}
          {attempt.referenceSolution && (
            <p className="solution"><b>Решение.</b> {attempt.referenceSolution}</p>
          )}
        </div>
      )}

      {done && (
        <div className="row">
          {onNext && <button type="button" className="primary" onClick={onNext}>{nextLabel}</button>}
          {children}
        </div>
      )}
    </form>
  );
}
