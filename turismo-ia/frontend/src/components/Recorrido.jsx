import { guardarConConfirmacion } from '../guardar.js'

const TITULOS = {
  falta_informacion: 'Falta información para armar el itinerario',
  contradictorio: 'Hay datos que no coinciden',
  fuera_de_caso: 'Esto no parece un plan para Bogotá',
}

const fechaLocal = (fecha) => new Date(fecha.replace(' ', 'T') + 'Z').toLocaleString('es-CO')
const pesos = (valor) => '$' + valor.toLocaleString('es-CO')

function Vacio() {
  return (
    <div className="estado-vacio">
      <svg viewBox="0 0 200 90" aria-hidden="true">
        <path d="M20 66 C60 66 60 24 100 24 S140 66 180 66" fill="none" stroke="#9FB5AF" strokeWidth="2" strokeDasharray="5 6" />
        <circle cx="20" cy="66" r="8" fill="#0F2F2A" />
        <circle cx="100" cy="24" r="8" fill="#B4452B" />
        <circle cx="180" cy="66" r="8" fill="#0F2F2A" />
      </svg>
      <h2>Aquí aparecerá tu itinerario</h2>
      <p>Verás las paradas con su costo y duración, el mapa de cada lugar y las fuentes que se usaron.</p>
    </div>
  )
}

function Cargando() {
  return (
    <div className="estado-vacio" role="status">
      <div className="puntos"><i /><i /><i /></div>
      <h2>Armando tu itinerario</h2>
      <p>Estamos revisando los lugares, las guías y el mapa. Puede tardar hasta un minuto.</p>
    </div>
  )
}

export default function Recorrido({ caso, cargando, onAjustar, ...acciones }) {
  if (cargando) return <section className="panel"><Cargando /></section>
  if (!caso) return <section className="panel"><Vacio /></section>

  const { analisis, recomendacion: rec } = caso
  return (
    <section className="panel recorrido">
      {analisis && analisis.estado !== 'completo' && (
        <div>
          <h2>{TITULOS[analisis.estado]}</h2>
          <p className="ayuda">Responde estas preguntas en el cuadro de la izquierda:</p>
          <ul className="preguntas">{analisis.preguntas.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}

      {rec && (
        <>
          <h2>{rec.titulo}</h2>
          <p className="resumen">{rec.resumen}</p>

          <ol className="ruta">
            {rec.paradas.map((p, i) => (
              <li key={i} className="parada">
                <span className="parada-numero">{i + 1}</span>
                <div>
                  <h3>{p.lugar}</h3>
                  {p.motivo && <p>{p.motivo}</p>}
                  {p.verificado ? (
                    <p className="datos">
                      <span className={`origen origen-${p.origen === 'Datos propios' ? 'propio' : 'externo'}`}>{p.origen}</span>
                      <span>
                        {p.costo_cop == null ? 'Precio no confirmado'
                          : p.costo_es_estimado ? `≈ ${pesos(p.costo_cop)} (estimado)` : pesos(p.costo_cop)}
                      </span>
                      <span>{p.duracion_es_estimada ? `≈ ${p.duracion_h} h (estimado)` : `${p.duracion_h} h`}</span>
                      {p.distancia_km != null && <span>{p.distancia_km} km en línea recta</span>}
                      <a target="_blank" rel="noreferrer"
                        href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(p.lugar + ', Bogotá')}`}>
                        Ver en el mapa
                      </a>
                    </p>
                  ) : <p className="datos"><span className="sin-verificar">No confirmado en las fuentes: verifícalo antes de ir</span></p>}
                  {p.direccion && <p className="nota">{p.direccion}</p>}
                  {p.nota && <p className="nota">{p.nota}</p>}
                </div>
              </li>
            ))}
          </ol>

          <div className="totales">
            <div><small>Costo estimado</small><b>{pesos(rec.costo_total_cop)}</b></div>
            <div><small>Tiempo en visitas</small><b>{rec.horas_totales} h</b></div>
          </div>

          {(rec.alternativas || []).length > 0 && (
            <div className="alternativas">
              <h3>Otras opciones que encontré</h3>
              {rec.alternativas.map((g, i) => (
                <p key={i}>
                  <b>{g.interes}:</b>{' '}
                  {g.lugares.map((l) => `${l.nombre}${l.distancia_km != null ? ` (${l.distancia_km} km)` : ''}${l.costo_cop != null ? ` (${pesos(l.costo_cop)})` : ''}`).join(' · ')}
                </p>
              ))}
              <p className="ayuda">Pide cambios con «Ajustar itinerario», por ejemplo: "cambia el restaurante por X".</p>
            </div>
          )}

          {rec.advertencias.map((a, i) => <p key={i} className="aviso">{a}</p>)}
          <p className="fuentes">
            Fuentes: {rec.fuentes.join(', ')}
            {(rec.enlaces || []).map((e) => (
              <span key={e.url}> · <a target="_blank" rel="noreferrer" href={e.url}>{e.titulo}</a></span>
            ))}
          </p>

          <div className="acciones">
            <button className="btn-primario" onClick={() => guardarConConfirmacion(caso, acciones)}>
              Guardar itinerario
            </button>
            <button className="btn-secundario" onClick={onAjustar}>Ajustar itinerario</button>
          </div>
          {caso.itinerarios.map((i) => (
            <p key={i.id} className="guardado">Guardado #{i.id} · {fechaLocal(i.fecha)}</p>
          ))}
        </>
      )}
    </section>
  )
}
