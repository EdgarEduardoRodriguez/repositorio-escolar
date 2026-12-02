import React from "react";
import hero from "../../repositorio-escolar-hero-bob.png";

const features = [
  ["Organizar materiales", "La propuesta agrupa documentos y recursos por curso para mantener una estructura clara y fácil de recorrer."],
  ["Facilitar la consulta", "Busca reunir los materiales de clase en un punto común y reducir el tiempo dedicado a localizarlos."],
  ["Concentrar entregas", "Prevé un espacio personal para las entregas de cada estudiante, con acceso según su perfil y curso."],
];

export default function Home() {
  return <>
    <a className="skip-link" href="#contenido">Saltar al contenido</a>
    <header className="site-header">
      <a className="brand" href="/"><span className="brand-mark" aria-hidden="true">R</span> Repositorio Escolar</a>
      <nav aria-label="Navegación principal"><a href="#proyecto">Proyecto</a><a href="#funciones">Funciones</a><a href="#equipo">Equipo</a><a href="/login">Iniciar sesión</a><a className="button" href="/registro">Crear cuenta</a></nav>
    </header>
    <main id="contenido" className="landing-page">
      <section className="landing-hero" aria-labelledby="hero-title">
        <div className="landing-hero-content">
          <p className="landing-eyebrow">Entrega continua activa en AWS · Práctica 16</p>
          <h1 id="hero-title">El conocimiento escolar, organizado y disponible</h1>
          <p>Un espacio pensado para reunir materiales de clase, documentos y entregas en un solo lugar, con una organización clara por curso.</p>
          <div className="landing-actions"><a className="button button-primary" href="#proyecto">Conocer el proyecto</a><a className="button" href="/login">Iniciar sesión</a></div>
        </div>
        <img className="landing-hero-image" src={hero} alt="Bob Esponja leyendo un libro" width="428" />
      </section>
      <section id="proyecto" className="landing-section landing-intro" aria-labelledby="project-title">
        <div><p className="landing-eyebrow">¿Qué es el Repositorio Escolar?</p><h2 id="project-title">Un punto de encuentro para los documentos de tus cursos</h2></div>
        <div><p>Repositorio Escolar es un proyecto académico del equipo The Boys que busca centralizar la información escolar que suele quedar dispersa entre correos, chats, memorias USB y distintos dispositivos.</p><p>Su propósito es facilitar la organización y consulta de materiales, guías y evidencias, para que estudiantes y docentes encuentren lo que necesitan en un espacio común.</p></div>
      </section>
      <section id="funciones" className="landing-section landing-muted" aria-labelledby="functions-title">
        <p className="landing-eyebrow">¿Para qué sirve?</p><h2 id="functions-title">Menos archivos dispersos, más organización</h2>
        <div className="landing-cards">{features.map(([title, description], index) => <article key={title}><span className="landing-number" aria-hidden="true">0{index + 1}</span><h3>{title}</h3><p>{description}</p></article>)}</div>
        <p className="landing-status">Proyecto en desarrollo. Las pantallas de registro e inicio de sesión son vistas previas; todavía no crean cuentas ni sesiones reales.</p>
      </section>
      <section id="equipo" className="landing-section landing-intro" aria-labelledby="team-title">
        <div><p className="landing-eyebrow">Equipo responsable</p><h2 id="team-title">The Boys · Grupo 503</h2><p>Proyecto desarrollado para la asignatura de Cómputo en la Nube.</p></div>
        <ul className="landing-team"><li>Edgar Eduardo Rodríguez Briseño</li><li>Carlos Giovanny Estrada Avalos</li></ul>
      </section>
    </main>
    <footer className="site-footer"><span>Repositorio Escolar · The Boys</span><span>Materiales y entregas organizados en la nube</span></footer>
  </>;
}
