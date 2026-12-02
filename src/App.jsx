import React, { useEffect } from "react";
import Home from "./pages/Home.jsx";
import AuthPage from "./pages/AuthPage.jsx";
import FilesPage from "./pages/FilesPage.jsx";

export default function App({ path = window.location.pathname }) {
  const home = path === "/" || path === "/index.html";
  const login = path === "/login" || path === "/login.html";
  const register = path === "/registro" || path === "/registro.html";
  const files = path === "/mis-archivos";
  useEffect(() => {
    document.title = `${home ? "Inicio" : login ? "Iniciar sesión" : register ? "Crear cuenta" : files ? "Mis archivos" : "Página no encontrada"} | Repositorio Escolar`;
  }, [home, login, register, files]);
  if (home) return <Home />;
  if (login || register) return <AuthPage key={register ? "register" : "login"} registration={register} />;
  if (files) return <FilesPage />;
  return (
    <main className="error-page">
      <p className="eyebrow">Error 404</p>
      <h1>Página no encontrada</h1>
      <p>La dirección que buscas no existe en el Repositorio Escolar.</p>
      <a className="button button-primary" href="/">Volver al inicio</a>
    </main>
  );
}
