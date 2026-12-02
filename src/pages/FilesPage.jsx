import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import "./files.css";

const FILE_LIMIT = 25 * 1024 * 1024;
const date = new Intl.DateTimeFormat("es-MX", { dateStyle: "medium" });
const icons = {
  folder: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
  file: "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6M8 14h8M8 17h6",
  upload: "M12 16V4M7 9l5-5 5 5M4 15v5h16v-5",
  download: "M12 4v12m-5-5 5 5 5-5M4 17v3h16v-3",
  move: "M3 7h7l2 2h8v5M3 7v12h9M14 17h7m-3-3 3 3-3 3",
  plus: "M12 5v14M5 12h14",
  search: "M20 20l-4-4m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z",
};

function Icon({ name, size = 20 }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    <path d={icons[name]} />
  </svg>;
}

function folderUrl(id = "") {
  return id ? `/mis-archivos?folder=${encodeURIComponent(id)}` : "/mis-archivos";
}

function pathTo(folders, id) {
  const result = [];
  for (let item = folders.get(id); item; item = folders.get(item.parent)) result.unshift(item);
  return result;
}

function sizeLabel(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  return bytes < 1024 ** 2 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

function FileDialog({ mode, folders, folder, onClose, onSave }) {
  const dialog = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const creating = mode.type === "folder";
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const value = new FormData(event.currentTarget).get(creating ? "name" : "folder");
    setBusy(true);
    setError("");
    try {
      await onSave(value);
      onClose();
    } catch (problem) {
      setError(problem.message);
    } finally {
      setBusy(false);
    }
  }

  return <dialog ref={dialog} className="files-dialog" aria-labelledby="files-dialog-title" onCancel={event => {
    event.preventDefault();
    if (!busy) onClose();
  }}>
    <form onSubmit={submit}>
      <h2 id="files-dialog-title">{creating ? "Nueva carpeta" : "Mover archivo"}</h2>
      <p>{creating ? "Organiza tus documentos por materia o actividad." : mode.file.name}</p>
      {creating
        ? <label>Nombre de la carpeta<input name="name" placeholder="Ej. Cómputo en la Nube" maxLength={80} required autoFocus /></label>
        : <label>Carpeta de destino<select name="folder" defaultValue={folder} autoFocus>
          <option value="">Mis archivos</option>
          {[...folders.values()].map(item => <option key={item.id} value={item.id}>
            {pathTo(folders, item.id).map(entry => entry.name).join(" / ")}
          </option>)}
        </select></label>}
      {error && <p className="files-error" role="alert">{error}</p>}
      <div className="files-dialog-actions">
        <button className="files-button" type="button" disabled={busy} onClick={onClose}>Cancelar</button>
        <button className="files-button is-primary" disabled={busy}>{busy ? "Guardando…" : creating ? "Crear carpeta" : "Mover archivo"}</button>
      </div>
    </form>
  </dialog>;
}

export default function FilesPage() {
  const folder = new URLSearchParams(window.location.search).get("folder") || "";
  const input = useRef(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [working, setWorking] = useState(false);
  const [expired, setExpired] = useState(false);
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState("recent");
  const [dialog, setDialog] = useState(null);
  const listPath = `/repository?folder=${encodeURIComponent(folder)}`;

  useEffect(() => {
    let active = true;
    api(listPath).then(result => { if (active) setData(result); }).catch(problem => {
      if (!active) return;
      setExpired(problem.status === 401);
      setError(problem.message);
    });
    return () => { active = false; };
  }, [listPath]);

  const folders = new Map((data?.folders || []).map(item => [item.id, item]));
  const path = pathTo(folders, folder);
  const here = path.at(-1)?.name || "Mis archivos";
  const query = filter.trim().toLocaleLowerCase("es");
  const matches = item => item.name.toLocaleLowerCase("es").includes(query);
  const subfolders = (data?.folders || []).filter(item => item.parent === folder && matches(item));
  const files = (data?.files || []).filter(matches);
  if (sort === "name") files.sort((a, b) => a.name.localeCompare(b.name, "es", { numeric: true }));
  const canEdit = data && !expired && !working;

  async function refresh() {
    setData(await api(listPath));
  }

  async function upload(event) {
    const selected = [...event.target.files];
    event.target.value = "";
    if (!selected.length || !canEdit) return;
    setWorking(true);
    setError("");
    setStatus("");
    const failed = [];
    let uploaded = 0;
    try {
      for (const [index, file] of selected.entries()) {
        setStatus(`Subiendo ${index + 1} de ${selected.length}…`);
        try {
          if (file.size === 0 || file.size > FILE_LIMIT) throw new Error("Elige un archivo de 1 byte a 25 MB.");
          const form = new FormData();
          form.append("file", file);
          form.append("folder", folder);
          await api("/repository/files", { method: "POST", form });
          uploaded++;
        } catch (problem) {
          failed.push(`${file.name}: ${problem.message}`);
          if (problem.status === 401) {
            setExpired(true);
            break;
          }
        }
      }
      if (uploaded) {
        await refresh();
        setFilter("");
      }
    } catch (problem) {
      failed.push(problem.message);
      if (problem.status === 401) setExpired(true);
    } finally {
      setError(failed.join("\n"));
      setStatus(uploaded === 1 ? "1 archivo subido." : uploaded ? `${uploaded} archivos subidos.` : "");
      setWorking(false);
    }
  }

  async function save(value) {
    const creating = dialog.type === "folder";
    try {
      const result = creating
        ? await api("/repository/folders", { method: "POST", data: { name: value, parent: folder } })
        : await api(`/repository/files/${dialog.file.id}`, { method: "PATCH", data: { folder: value } });
      if (creating) {
        setData(previous => ({ ...previous, folders: [...previous.folders, result].sort((a, b) => a.name.localeCompare(b.name, "es")) }));
        setFilter("");
      } else if (value !== folder) {
        setData(previous => ({ ...previous, files: previous.files.filter(item => item.id !== dialog.file.id) }));
      }
      setStatus(creating ? "Carpeta creada." : "Archivo movido.");
    } catch (problem) {
      if (problem.status === 401) setExpired(true);
      throw problem;
    }
  }

  async function logout() {
    try {
      await api("/auth/logout", { method: "POST" });
      window.location.assign("/login");
    } catch (problem) {
      setError(problem.message);
    }
  }

  return <div className="files-workspace">
    <a className="skip-link" href="#files-main">Saltar a mis archivos</a>
    <header className="files-header">
      <a className="files-brand" href="/"><span aria-hidden="true">R</span> Repositorio Escolar</a>
      {data && !expired && <div className="files-account">
        <span title={data.user.name}>{data.user.name}</span>
        <button className="files-button" onClick={logout}>Cerrar sesión</button>
      </div>}
    </header>
    <main id="files-main" className="files-main">
      <nav aria-label="Ruta de carpetas" className="files-breadcrumb">
        {path.length ? <a href={folderUrl()}>Mis archivos</a> : <span aria-current="page">Mis archivos</span>}
        {path.map((item, index) => <React.Fragment key={item.id}>
          <span aria-hidden="true">/</span>
          {index === path.length - 1 ? <span aria-current="page">{item.name}</span> : <a href={folderUrl(item.id)}>{item.name}</a>}
        </React.Fragment>)}
      </nav>
      <div className="files-title">
        <div>
          <h1>{here}</h1>
          <p>{data?.storage === "s3" ? "Tus documentos privados en la nube." : "Organiza tus documentos en carpetas."}</p>
        </div>
        {data && !expired && <div className="files-actions">
          <button className="files-button" disabled={!canEdit} onClick={() => setDialog({ type: "folder" })}><Icon name="plus" />Nueva carpeta</button>
          <button className="files-button is-primary" disabled={!canEdit} onClick={() => input.current.click()}><Icon name="upload" />Subir archivos</button>
          <input ref={input} type="file" hidden multiple onChange={upload} accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.csv,.odt,.ods,.odp,.png,.jpg,.jpeg,.webp,.zip" />
        </div>}
      </div>
      {data?.storage === "local" && <p className="files-local">Modo local · los archivos se guardan en este servidor.</p>}
      {status && <p className="files-status" role="status">{status}</p>}
      {error && <p className="files-error" role="alert">{error}</p>}
      {expired && <a className="files-button is-primary" href="/login">Iniciar sesión</a>}
      {!data && !error && <p role="status">Cargando archivos…</p>}
      {!data && error && !expired && <a className="files-button" href={folderUrl()}>Volver a Mis archivos</a>}
      {data && !expired && <section className="files-browser" aria-label="Contenido de la carpeta" aria-busy={working}>
        <div className="files-controls">
          <label className="files-search"><Icon name="search" /><span className="sr-only">Buscar en esta carpeta</span>
            <input type="search" placeholder="Buscar en esta carpeta" value={filter} onChange={event => setFilter(event.target.value)} />
          </label>
          <label className="files-sort">Ordenar <select value={sort} onChange={event => setSort(event.target.value)}>
            <option value="recent">Más recientes</option><option value="name">Por nombre</option>
          </select></label>
        </div>
        {subfolders.length > 0 && <ul className="files-folders" aria-label="Carpetas">
          {subfolders.map(item => <li key={item.id}>
            <a href={folderUrl(item.id)}><Icon name="folder" size={24} /><span>{item.name}</span><span aria-hidden="true">›</span></a>
          </li>)}
        </ul>}
        {files.length > 0 && <ul className="files-list" aria-label="Documentos">
          {files.map(file => <li key={file.id}>
            <div className="files-file-label"><Icon name="file" size={24} /><div>
              <strong>{file.name}</strong><small>{sizeLabel(file.size)} · {date.format(new Date(file.uploaded_at * 1000))}</small>
            </div></div>
            <div className="files-row-actions">
              <button className="files-button" disabled={!canEdit} aria-label={`Mover ${file.name}`} onClick={() => setDialog({ type: "move", file })}><Icon name="move" />Mover</button>
              <a className="files-button" aria-label={`Descargar ${file.name}`} href={`/api/repository/files/${file.id}/download`}><Icon name="download" />Descargar</a>
            </div>
          </li>)}
        </ul>}
        {files.length === 0 && subfolders.length === 0 && <div className="files-empty">
          <Icon name={query ? "search" : "folder"} size={44} />
          <h2>{query ? "Sin resultados" : "Esta carpeta está vacía"}</h2>
          <p>{query ? "Prueba con otro nombre." : "Crea una carpeta o sube tus primeros documentos."}</p>
        </div>}
      </section>}
      {data && !expired && <p className="files-help">Documentos, imágenes y ZIP de hasta 25 MB por archivo.</p>}
    </main>
    {dialog && <FileDialog mode={dialog} folders={folders} folder={folder} onClose={() => setDialog(null)} onSave={save} />}
  </div>;
}
