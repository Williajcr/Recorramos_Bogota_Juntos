// Trazabilidad: que agentes, herramientas y fuentes participaron
export default function Detalle({ caso }) {
  return (
    <section className="panel detalle">
      <details>
        <summary>Cómo se armó: agentes, herramientas y fuentes ({caso.trazas.length} pasos)</summary>
        <ol className="traza">
          {caso.trazas.map((t, i) => (
            <li key={i}>
              <span className={`agente agente-${t.agente.toLowerCase()}`}>{t.agente}</span>
              <b>{t.herramienta}</b>
              <code>{t.resultado.slice(0, 220)}</code>
            </li>
          ))}
        </ol>
      </details>
      {caso.analisis && (
        <details>
          <summary>Análisis en JSON</summary>
          <pre>{JSON.stringify(caso.analisis, null, 2)}</pre>
        </details>
      )}
    </section>
  )
}
