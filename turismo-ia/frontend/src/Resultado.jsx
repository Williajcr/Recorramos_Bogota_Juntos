import { guardarConConfirmacion } from './guardar.js'

export default function Resultado({ caso, ...acciones }) {
  const { analisis, recomendacion: rec } = caso
  return (
    <>
      {analisis && analisis.estado !== 'completo' && (
        <div className="tarjeta">
          <h2>Necesito una aclaración ({analisis.estado.replaceAll('_', ' ')})</h2>
          <ul>{analisis.preguntas.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}

      {rec && (
        <div className="tarjeta">
          <h2>{rec.titulo}</h2>
          <p>{rec.resumen}</p>
          <ol>
            {rec.paradas.map((p, i) => (
              <li key={i}>
                <b>{p.lugar}</b> {p.motivo}
                {p.verificado ? (
                  <div>
                    ${p.costo_cop.toLocaleString('es-CO')} · {p.duracion_h} h ·{' '}
                    <a target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=17/${p.lat}/${p.lon}`}>ver mapa</a>
                  </div>
                ) : <div>Sin verificar</div>}
              </li>
            ))}
          </ol>
          <p>Costo estimado: ${rec.costo_total_cop.toLocaleString('es-CO')} · Tiempo en visitas: {rec.horas_totales} h</p>
          {rec.advertencias.map((a, i) => <p key={i} className="aviso">{a}</p>)}
          <small>Fuentes: {rec.fuentes.join(', ')} · Mapas © colaboradores de OpenStreetMap</small>
          <p><button onClick={() => guardarConConfirmacion(caso, acciones)}>Guardar itinerario</button></p>
          {caso.itinerarios.map((i) => <div key={i.id}>Guardado #{i.id}: {i.titulo} ({i.fecha} UTC)</div>)}
        </div>
      )}

      {analisis && (
        <details className="tarjeta">
          <summary>Análisis en JSON</summary>
          <pre>{JSON.stringify(analisis, null, 2)}</pre>
        </details>
      )}
      <details className="tarjeta">
        <summary>Trazabilidad ({caso.trazas.length} pasos)</summary>
        {caso.trazas.map((t, i) => (
          <p key={i}><b>{t.agente}</b> → {t.herramienta}<br /><small>{t.resultado.slice(0, 200)}</small></p>
        ))}
      </details>
    </>
  )
}
