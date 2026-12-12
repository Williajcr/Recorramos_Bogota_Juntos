import { useState } from 'react'
import { api } from './api.js'
import { guardarConConfirmacion } from './guardar.js'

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
    <div className="tarjeta">
      <h2>Chat del caso</h2>
      {caso.mensajes.map((m, i) => <p key={i} className={m.rol}><b>{m.rol}:</b> {m.texto}</p>)}
      {ultima?.fuentes.length > 0 && <small>Fuentes de la última respuesta: {ultima.fuentes.join(', ')}</small>}
      {ultima?.proponer_guardado && (
        <p><button onClick={() => guardarConConfirmacion(caso, acciones)}>Confirmar y guardar</button></p>
      )}
      <form onSubmit={enviar}>
        <input required maxLength="1000" value={texto} placeholder="Haz una pregunta" onChange={(e) => setTexto(e.target.value)} />
        <button disabled={cargando}>Preguntar</button>
      </form>
    </div>
  )
}
