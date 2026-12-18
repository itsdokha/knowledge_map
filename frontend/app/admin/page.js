"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/user";

function emptyTask() {
  return {
    type: "choice", text: "", elements: [], referenceSolution: "",
    options: [{ id: "a", text: "" }, { id: "b", text: "" }], correctOptionId: "a",
    value: "", tolerance: "0", hint: "",
  };
}

export default function AdminPage() {
  const user = useRequireUser();
  const router = useRouter();
  const [courses, setCourses] = useState([]);
  const [courseId, setCourseId] = useState("");
  const [elements, setElements] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [taskId, setTaskId] = useState(null);
  const [form, setForm] = useState(emptyTask);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!user) return;
    if (user.role !== "admin") {
      router.replace("/sections");
      return;
    }
    api("/courses")
      .then((items) => {
        setCourses(items);
        setCourseId((current) => current || items[0]?.id || "");
      })
      .catch((e) => setError(e.message));
  }, [user, router]);

  useEffect(() => {
    if (!courseId || user?.role !== "admin") return;
    Promise.all([
      api(`/admin/courses/${courseId}/elements`),
      api(`/admin/courses/${courseId}/tasks`),
    ])
      .then(([newElements, newTasks]) => {
        setElements(newElements);
        setTasks(newTasks);
        setTaskId(null);
        setForm(emptyTask());
      })
      .catch((e) => setError(e.message));
  }, [courseId, user]);

  async function importCourse(event) {
    event.preventDefault();
    if (!file) return setError("Выберите файл .json или .csv");
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await api("/admin/courses/import-file", {
        method: "POST",
        body: { filename: file.name, content: await file.text(), title: title || null },
      });
      const updated = await api("/courses");
      setCourses(updated);
      setCourseId(created.id);
      setFile(null);
      setTitle("");
      event.target.reset();
      setNotice(`Курс «${created.title}» загружен`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function editTask(task) {
    setTaskId(task.id);
    setForm({ ...task, value: task.value ?? "", tolerance: String(task.tolerance ?? 0) });
    setError("");
    setNotice("");
  }

  function newTask() {
    setTaskId(null);
    setForm(emptyTask());
    setError("");
    setNotice("");
  }

  function toggleElement(id) {
    setForm((current) => ({
      ...current,
      elements: current.elements.includes(id)
        ? current.elements.filter((elementId) => elementId !== id)
        : [...current.elements, id],
    }));
  }

  function changeType(type) {
    setForm((current) => ({
      ...current,
      type,
      options: type === "choice" && current.options.length < 2 ? emptyTask().options : current.options,
      correctOptionId: type === "choice" && !current.correctOptionId ? "a" : current.correctOptionId,
    }));
  }

  async function saveTask(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const body = {
        ...form,
        value: form.type === "numeric" && form.value !== "" ? Number(form.value) : null,
        tolerance: Number(form.tolerance),
      };
      const saved = await api(taskId ? `/admin/tasks/${taskId}` : `/admin/courses/${courseId}/tasks`, {
        method: taskId ? "PUT" : "POST", body,
      });
      setTasks(await api(`/admin/courses/${courseId}/tasks`));
      setTaskId(saved.id);
      setNotice("Задание сохранено");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteTask() {
    if (!taskId || !window.confirm("Удалить это задание?")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(`/admin/tasks/${taskId}`, { method: "DELETE" });
      setTasks(await api(`/admin/courses/${courseId}/tasks`));
      newTask();
      setNotice("Задание удалено");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (!user || user.role !== "admin") return <p className="muted center-pad">Загрузка…</p>;

  return (
    <div className="page admin-page">
      <p className="eyebrow">Администратор курса</p>
      <h1>Курсы и задания</h1>
      <p className="lead">Загрузите структуру курса, затем добавьте задания к его элементам.</p>
      {error && <p className="error admin-message" role="alert">{error}</p>}
      {notice && <p className="admin-message" role="status">{notice}</p>}

      <section className="card admin-section">
        <h2>Загрузить курс</h2>
        <p className="muted small">JSON: модель курса с элементами и заданиями. CSV: элементы с колонками id, type, title, description, parent, prerequisites; пререквизиты разделяются точкой с запятой.</p>
        <form className="admin-form" onSubmit={importCourse}>
          <label>Файл .json или .csv
            <input type="file" accept=".json,.csv" required onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>
          <label>Название курса (необязательно)
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Можно оставить название из файла" />
          </label>
          <button className="primary" disabled={busy}>Загрузить</button>
        </form>
      </section>

      <section className="admin-section">
        <h2>Банк заданий</h2>
        <label>Курс
          <select value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            {courses.map((course) => <option key={course.id} value={course.id}>{course.title}</option>)}
          </select>
        </label>
        <div className="admin-grid">
          <div className="card admin-list">
            <div className="row admin-list-head"><h3>Задания ({tasks.length})</h3><button type="button" className="button" onClick={newTask}>Новое</button></div>
            {tasks.map((task) => (
              <button key={task.id} type="button" className={`admin-task ${task.id === taskId ? "selected" : ""}`} onClick={() => editTask(task)}>
                <span>{task.type === "choice" ? "Выбор" : "Число"}</span> {task.text}
              </button>
            ))}
          </div>

          <form className="card admin-form" onSubmit={saveTask}>
            <h3>{taskId ? "Редактировать задание" : "Новое задание"}</h3>
            <label>Тип задания
              <select value={form.type} onChange={(e) => changeType(e.target.value)}>
                <option value="choice">Выбор одного варианта</option>
                <option value="numeric">Числовой ответ</option>
              </select>
            </label>
            <label>Условие
              <textarea required value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
            </label>
            <fieldset className="admin-elements">
              <legend>Элементы курса (выберите хотя бы один)</legend>
              {elements.map((element) => (
                <label key={element.id}>
                  <input type="checkbox" checked={form.elements.includes(element.id)} onChange={() => toggleElement(element.id)} />
                  {element.title}
                </label>
              ))}
            </fieldset>
            {form.type === "choice" ? (
              <div className="admin-form">
                <h4>Варианты ответа</h4>
                {form.options.map((option, index) => (
                  <div className="admin-option" key={option.id}>
                    <input type="radio" name="correct" checked={form.correctOptionId === option.id}
                      onChange={() => setForm({ ...form, correctOptionId: option.id })} aria-label="Правильный вариант" />
                    <input required value={option.text} onChange={(e) => setForm({ ...form,
                      options: form.options.map((item, i) => i === index ? { ...item, text: e.target.value } : item),
                    })} placeholder={`Вариант ${index + 1}`} />
                    <button type="button" className="link-button" disabled={form.options.length <= 2}
                      onClick={() => setForm({ ...form, options: form.options.filter((_, i) => i !== index),
                        correctOptionId: form.correctOptionId === option.id ? form.options.find((_, i) => i !== index).id : form.correctOptionId,
                      })}>Удалить</button>
                  </div>
                ))}
                <button type="button" className="button" onClick={() => setForm({ ...form,
                  options: [...form.options, { id: crypto.randomUUID(), text: "" }],
                })}>Добавить вариант</button>
              </div>
            ) : (
              <div className="admin-form">
                <label>Правильный ответ
                  <input type="number" step="any" required value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} />
                </label>
                <label>Допуск
                  <input type="number" step="any" min="0" required value={form.tolerance} onChange={(e) => setForm({ ...form, tolerance: e.target.value })} />
                </label>
                <label>Подсказка (необязательно)
                  <input value={form.hint} onChange={(e) => setForm({ ...form, hint: e.target.value })} />
                </label>
              </div>
            )}
            <label>Эталонное решение
              <textarea required value={form.referenceSolution} onChange={(e) => setForm({ ...form, referenceSolution: e.target.value })} />
            </label>
            <div className="row">
              <button className="primary" disabled={busy || !courseId || form.elements.length === 0}>Сохранить</button>
              {taskId && <button type="button" className="button" disabled={busy} onClick={deleteTask}>Удалить</button>}
            </div>
          </form>
        </div>
      </section>
    </div>
  );
}
