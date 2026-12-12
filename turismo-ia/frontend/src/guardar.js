import { api } from './api.js'

// Pide confirmacion antes de modificar registros (guardar el itinerario)
export function guardarConConfirmacion(caso, { ejecutar, setCaso, setAviso }) {
  if (!window.confirm('¿Quieres guardar este itinerario?')) return
  ejecutar(async () => {
    const respuesta = await api.guardar(caso.id)
    setCaso(await api.caso(caso.id))
    setAviso({ texto: respuesta.mensaje, error: false })
  })
}
