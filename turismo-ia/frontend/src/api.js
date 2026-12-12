// Todas las peticiones al backend pasan por aqui
async function pedir(url, opciones) {
  let respuesta
  try {
    respuesta = await fetch('/api' + url, opciones)
  } catch {
    throw new Error('No hay conexión con el servidor. Revisa que la terminal de Python siga encendida.')
  }
  const datos = await respuesta.json().catch(() => ({}))
  if (!respuesta.ok) {
    const detalle = typeof datos.detail === 'string' ? datos.detail : 'Revisa los datos que enviaste e inténtalo de nuevo.'
    throw new Error(detalle)
  }
  return datos
}

const json = (cuerpo) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(cuerpo),
})

export const api = {
  analizar: (formulario) => pedir('/analizar', { method: 'POST', body: formulario }),
  chat: (id, texto) => pedir(`/casos/${id}/chat`, json({ texto })),
  guardar: (id) => pedir('/itinerarios', json({ caso_id: id, confirmado: true })),
  subir: (formulario) => pedir('/documentos', { method: 'POST', body: formulario }),
  documentos: () => pedir('/documentos'),
  lugares: () => pedir('/lugares'),
  casos: () => pedir('/casos'),
  caso: (id) => pedir(`/casos/${id}`),
}
