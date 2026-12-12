import { useState } from 'react'
import { api } from '../api.js'
import { guardarConConfirmacion } from '../guardar.js'
import Texto from './Texto.jsx'

// Chat del caso: el asistente conoce el historial y el itinerario
export default function Chat({ caso, cargando, ...acciones }) {
  const [texto, setTexto] = useState('')
  const [ultima, setUltima] = useState(null)

  const enviar = (evento) => {
    evento.preventDefault()
    acciones.ejecutar(async () => {
      setUltima(await api.chat(caso.id, texto))
      setTexto('')
      acciones.setCaso(await api.caso(caso.id))
    })
  }

  return (
    <section className="panel chat">
      <h2>Pregunta sobre tu itinerario</h2>
      <p className="ayuda">Aquí resuelves dudas. Para cambiar las paradas, usa «Ajustar itinerario».</p>
      <div className="mensajes">
        {caso.mensajes.map((m, i) => (
          <div key={i} className={`burbuja burbuja-${m.rol}`}><Texto>{m.texto}</Texto></div>
        ))}
      </div>
      {ultima?.fuentes.length > 0 && <p className="fuentes">Fuentes de la última respuesta: {ultima.fuentes.join(', ')}</p>}
      {ultima?.proponer_guardado && (
        <button className="btn-secundario" onClick={() => guardarConConfirmacion(caso, acciones)}>
          Confirmar y guardar
        </button>
      )}
      <form className="chat-form" onSubmit={enviar}>
        <input required maxLength="1000" value={texto} placeholder="Haz una pregunta"
          aria-label="Tu pregunta" onChange={(e) => setTexto(e.target.value)} />
        <button className="btn-primario" disabled={cargando}>Preguntar</button>
      </form>
    </section>
  )
}
