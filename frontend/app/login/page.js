"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useUser } from "@/lib/user";

export default function LoginPage() {
  const [mode, setMode] = useState("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { setUser } = useUser();
  const router = useRouter();

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await api(mode === "register" ? "/auth/register" : "/auth/login", {
        method: "POST",
        body: { email, password },
      });
      setUser(user);
      router.push("/sections");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <section className="auth-intro">
        <h1>Карта вашего курса</h1>
        <p>
          Пройдите короткую диагностику, и Knowledge Map покажет, какие темы «Теории вероятностей» вы уже освоили,
          где пробелы и что изучать дальше.
        </p>
        <ul className="legend-list">
          <li><span className="dot" style={{ background: "var(--mastered)" }}>✓</span> освоено</li>
          <li><span className="dot" style={{ background: "var(--partial)" }}>½</span> частично освоено</li>
          <li><span className="dot" style={{ background: "var(--weak)" }}>!</span> слабое место</li>
          <li><span className="dot" style={{ background: "var(--not-studied)" }}>○</span> не изучено</li>
        </ul>
      </section>

      <form className="card auth-form" onSubmit={submit}>
        <div className="segmented">
          <button type="button" className={mode === "register" ? "on" : ""} onClick={() => setMode("register")}>Регистрация</button>
          <button type="button" className={mode === "login" ? "on" : ""} onClick={() => setMode("login")}>Вход</button>
        </div>
        <label>
          Email
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        </label>
        <label>
          Пароль
          <input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === "register" ? "new-password" : "current-password"} />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="primary" disabled={busy}>
          {mode === "register" ? "Зарегистрироваться" : "Войти"}
        </button>
      </form>
    </div>
  );
}
