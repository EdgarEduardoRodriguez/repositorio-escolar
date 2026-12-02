import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App.jsx";
import { validateField } from "./validation.js";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("Páginas React", () => {
  it("conserva la portada informativa y la imagen, sin consultas ni subida", () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    render(<App path="/" />);
    expect(screen.getByRole("img", { name: "Bob Esponja leyendo un libro" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Menos archivos dispersos, más organización" })).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByRole("button", { name: /Subir/ })).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it.each(["/login", "/login.html"])("abre el inicio de sesión en %s", path => {
    render(<App path={path} />);
    expect(screen.getByRole("heading", { name: "Inicia sesión en tu repositorio escolar" })).toBeTruthy();
  });

  it.each(["/registro", "/registro.html"])("abre el registro en %s", path => {
    render(<App path={path} />);
    expect(screen.getByLabelText("Confirma tu contraseña")).toBeTruthy();
  });

  it("muestra la página 404", () => {
    render(<App path="/no-existe" />);
    expect(screen.getByRole("heading", { name: "Página no encontrada" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Volver al inicio" }).getAttribute("href")).toBe("/");
  });

  it("valida campos vacíos y lleva el foco al primer error", async () => {
    const user = userEvent.setup();
    render(<App path="/login" />);
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    expect(screen.getAllByText("Completa este campo.")).toHaveLength(2);
    expect(document.activeElement).toBe(screen.getByLabelText("Correo electrónico"));
  });

  it("permite mostrar y ocultar la contraseña", async () => {
    const user = userEvent.setup();
    render(<App path="/login" />);
    await user.click(screen.getByRole("button", { name: "Mostrar" }));
    expect(screen.getByLabelText("Contraseña").type).toBe("text");
    await user.click(screen.getByRole("button", { name: "Ocultar" }));
    expect(screen.getByLabelText("Contraseña").type).toBe("password");
  });

  it("valida el correo con la contraseña visible", async () => {
    const user = userEvent.setup();
    render(<App path="/login" />);
    await user.type(screen.getByLabelText("Correo electrónico"), "correo-invalido");
    await user.click(screen.getByRole("button", { name: "Mostrar" }));
    await user.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    expect(screen.getByText("Escribe un correo electrónico válido.")).toBeTruthy();
  });

  it("valida confirmación y vuelve a comprobarla al cambiar contraseña", async () => {
    const user = userEvent.setup();
    render(<App path="/registro" />);
    const password = screen.getByLabelText("Contraseña");
    const confirmation = screen.getByLabelText("Confirma tu contraseña");
    await user.type(password, "demo1234");
    await user.type(confirmation, "otra1234");
    fireEvent.blur(confirmation);
    expect(screen.getByText("Las contraseñas no coinciden.")).toBeTruthy();
    await user.clear(password);
    await user.type(password, "otra1234");
    expect(screen.queryByText("Las contraseñas no coinciden.")).toBeNull();
  });

  it.each([false, true])("envía el formulario válido y muestra errores de Flask (registro=%s)", async registration => {
    const user = userEvent.setup();
    const fetch = vi.fn().mockResolvedValue({
      ok: false, status: registration ? 409 : 401,
      json: async () => ({ error: "Mensaje de Flask." }),
    });
    vi.stubGlobal("fetch", fetch);
    const local = vi.spyOn(Storage.prototype, "setItem");
    render(<App path={registration ? "/registro" : "/login"} />);
    if (registration) {
      await user.type(screen.getByLabelText("Nombre"), "Persona");
      await user.type(screen.getByLabelText("Apellido"), "Prueba");
      await user.type(screen.getByLabelText("Confirma tu contraseña"), "demo1234");
    }
    await user.type(screen.getByLabelText("Correo electrónico"), "demo@example.com");
    await user.type(screen.getByLabelText("Contraseña"), "demo1234");
    await user.click(screen.getByRole("button", { name: registration ? "Crear cuenta" : "Iniciar sesión" }));
    expect(await screen.findByText("Mensaje de Flask.")).toBeTruthy();
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe(registration ? "/api/auth/register" : "/api/auth/login");
    expect(options.headers["X-Repository-Request"]).toBe("1");
    expect(JSON.parse(options.body)).toMatchObject({ email: "demo@example.com", password: "demo1234" });
    expect(JSON.parse(options.body)).not.toHaveProperty("confirm_password");
    expect(local).not.toHaveBeenCalled();
    local.mockRestore();
  });
});

describe("Reglas de validación", () => {
  it("comprueba espacios, longitud y contraseña corta", () => {
    expect(validateField("email", "   ", "", false)).toBe("Completa este campo.");
    expect(validateField("first-name", "x".repeat(81), "", true)).toContain("80");
    expect(validateField("password", "corta", "", true)).toContain("8 caracteres");
  });
});
