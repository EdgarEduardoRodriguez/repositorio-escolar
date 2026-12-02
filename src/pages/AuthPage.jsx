import React, { useRef, useState } from "react";
import { validateField } from "../validation.js";
import { api } from "../api.js";

export default function AuthPage({ registration }) {
  const formRef = useRef(null);
  const statusRef = useRef(null);
  const [errors, setErrors] = useState({});
  const [visible, setVisible] = useState(false);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  function errorFor(input) {
    return validateField(input.id, input.value, formRef.current.elements.password.value, registration, input.validity.typeMismatch);
  }

  function blur(event) {
    if (event.target.tagName !== "INPUT") return;
    const input = event.target;
    setErrors(previous => ({ ...previous, [input.id]: errorFor(input) }));
  }

  function change(event) {
    const input = event.target;
    if (input.tagName !== "INPUT") return;
    setStatus("");
    const next = { ...errors };
    if (Object.hasOwn(errors, input.id)) next[input.id] = errorFor(input);
    if (input.id === "password" && Object.hasOwn(errors, "confirm-password")) {
      next["confirm-password"] = errorFor(formRef.current.elements.confirm_password);
    }
    setErrors(next);
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const fields = Array.from(formRef.current.querySelectorAll("input"));
    const next = Object.fromEntries(fields.map(input => [input.id, errorFor(input)]));
    setErrors(next);
    const invalid = fields.find(input => next[input.id]);
    if (invalid) {
      setStatus("Revisa los campos indicados antes de continuar.");
      invalid.focus();
      return;
    }
    const { email, password, given_name, family_name } = Object.fromEntries(new FormData(formRef.current));
    setBusy(true);
    setStatus("");
    try {
      await api(registration ? "/auth/register" : "/auth/login", {
        method: "POST", data: registration ? { email, password, given_name, family_name } : { email, password },
      });
      window.location.assign("/mis-archivos");
    } catch (error) {
      setStatus(error.status ? error.message : "No se pudo conectar con el repositorio. Intenta de nuevo.");
      requestAnimationFrame(() => statusRef.current?.focus());
    } finally {
      setBusy(false);
    }
  }

  function field(id, label, options = {}) {
    const password = id === "password";
    const props = {
      id, name: options.name || id, type: password ? (visible ? "text" : "password") : options.type || "text",
      placeholder: options.placeholder || label, autoComplete: options.autoComplete,
      maxLength: options.maxLength, minLength: options.minLength, required: true,
      "aria-describedby": `${options.help ? `${id}-help ` : ""}${id}-error`,
      "aria-invalid": Object.hasOwn(errors, id) ? Boolean(errors[id]) : undefined,
    };
    return (
      <div className="field">
        <label className={options.hideLabel ? "sr-only" : undefined} htmlFor={id}>{label}</label>
        {password ? <div className="password-wrap">
          <input {...props} />
          <button className="password-toggle" type="button" aria-controls={id} aria-pressed={visible} onClick={() => setVisible(value => !value)}>{visible ? "Ocultar" : "Mostrar"}</button>
        </div> : <input {...props} />}
        {options.help && <p className="field-help" id={`${id}-help`}>{options.help}</p>}
        <p className="field-error" id={`${id}-error`}>{errors[id] || ""}</p>
      </div>
    );
  }

  return (
    <main className={`auth-shell${registration ? "" : " login-shell"}`}>
      <a className="back-link" href="/" aria-label="Volver al inicio"><span aria-hidden="true">‹</span></a>
      <a className="auth-brand" href="/"><span className="brand-icon" aria-hidden="true">R</span> Repositorio Escolar</a>
      <h1>{registration ? "Empieza a organizar tus entregas con una cuenta" : "Inicia sesión en tu repositorio escolar"}</h1>
      <p className="intro">{registration ? "Un espacio para consultar materiales de tus cursos y mantener tus documentos escolares en un solo lugar." : "Vuelve a tus cursos, consulta tus materiales y continúa organizando tus entregas."}</p>
      <form ref={formRef} noValidate onSubmit={submit} onBlur={blur} onChange={change}>
        {registration && <fieldset><legend>Nombre</legend><div className="name-grid">
          {field("first-name", "Nombre", { name: "given_name", autoComplete: "given-name", maxLength: 80, hideLabel: true })}
          {field("last-name", "Apellido", { name: "family_name", autoComplete: "family-name", maxLength: 80, hideLabel: true })}
        </div></fieldset>}
        {field("email", "Correo electrónico", { type: "email", placeholder: "Tu correo electrónico", autoComplete: registration ? "email" : "username", maxLength: 254, help: registration ? "Utiliza el correo con el que accederás a tus cursos y entregas." : undefined })}
        {field("password", "Contraseña", { placeholder: registration ? "Crea una contraseña" : "Tu contraseña", autoComplete: registration ? "new-password" : "current-password", minLength: registration ? 8 : undefined, maxLength: 128, help: registration ? "Usa al menos 8 caracteres." : undefined })}
        {registration && field("confirm-password", "Confirma tu contraseña", { name: "confirm_password", type: "password", placeholder: "Repite tu contraseña", autoComplete: "new-password", maxLength: 128 })}
        <p ref={statusRef} className="form-status" role="status" aria-live="polite" tabIndex={-1} hidden={!status}>{status}</p>
        <button className="primary-button" type="submit" disabled={busy}>{busy ? "Un momento…" : registration ? "Crear cuenta" : "Iniciar sesión"}</button>
        <a className="secondary-button" href={registration ? "/login" : "/registro"}>{registration ? "Ya tengo una cuenta" : "Crear una cuenta"}</a>
      </form>
      <p className="auth-footnote">Repositorio Escolar · The Boys</p>
    </main>
  );
}
