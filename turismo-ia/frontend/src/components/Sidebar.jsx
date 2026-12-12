import Marca from './Marca.jsx'

// Barra lateral: itinerarios anteriores, documentos propios y estado del servidor
export default function Sidebar({ casos, caso, documentos, conectado, totalLugares, onNuevo, onAbrir, onSubir }) {
  const estado = conectado === null ? 'Conectando…'
    : conectado ? 'Servidor conectado' : 'Sin conexión con el servidor'

  return (
    <aside className="lateral">
      <div className="lateral-marca">
        <Marca />
        <b>Recorramos<br />Bogotá</b>
      </div>

      <button className="btn-claro" onClick={onNuevo}>+ Nuevo itinerario</button>

      <nav className="lateral-seccion" aria-label="Mis itinerarios">
        <h2>Mis itinerarios</h2>
        {casos.length === 0 && <p className="lateral-vacio">Aquí verás los itinerarios que armes.</p>}
        <ul className="lista-casos">
          {casos.map((c) => (
            <li key={c.id}>
              <button className={`caso ${caso?.id === c.id ? 'caso-activo' : ''}`} onClick={() => onAbrir(c.id)}>
                <span>#{c.id}</span> {c.descripcion}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="lateral-seccion">
        <h2>Documentos para consultar</h2>
        <p className="lateral-vacio">Fuentes: guía de Bogotá, {totalLugares} lugares propios, OpenStreetMap y búsqueda en internet.</p>
        <label className="btn-claro btn-archivo">
          Agregar PDF, TXT o CSV
          <input type="file" accept=".pdf,.txt,.csv" onChange={onSubir} />
        </label>
        <ul className="lista-docs">
          {documentos.map((d) => <li key={d.id}>{d.nombre}</li>)}
        </ul>
      </div>

      <div className="lateral-pie">
        <div className="estado">
          <i className={conectado === false ? 'punto punto-rojo' : conectado ? 'punto punto-verde' : 'punto'} />
          <span>{estado}</span>
        </div>
        <p>Los precios y horarios son de referencia. Confírmalos antes de ir.</p>
      </div>
    </aside>
  )
}
