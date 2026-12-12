import { useEffect, useState } from 'react'
import { api } from './api.js'
import Sidebar from './components/Sidebar.jsx'
import Hero from './components/Hero.jsx'
import Formulario from './components/Formulario.jsx'
import Recorrido from './components/Recorrido.jsx'
import Chat from './components/Chat.jsx'
import Detalle from './components/Detalle.jsx'

export default function App() {
  const [caso, setCaso] = useState(null)
  const [casos, setCasos] = useState([])
  const [documentos, setDocumentos] = useState([])
  const [texto, setTexto] = useState('')
  const [imagen, setImagen] = useState(null)
  const [claveArchivo, setClaveArchivo] = useState(0)   // cambia para limpiar el campo de foto
  const [cargando, setCargando] = useState(false)
  const [aviso, setAviso] = useState(null)               // { texto, error }
  const [conectado, setConectado] = useState(null)
  const [ajustando, setAjustando] = useState(false)    // cambiar un itinerario ya armado
  const [totalLugares, setTotalLugares] = useState(0)

  const refrescar = async () => {
    try {
      setCasos(await api.casos())
      setDocumentos(await api.documentos())
      setTotalLugares((await api.lugares()).total)
      setConectado(true)
    } catch {
      setConectado(false)
    }
  }
  useEffect(() => { refrescar() }, [])

  // Envuelve cada accion para mostrar la carga y los errores en un solo lugar
  const ejecutar = async (accion) => {
    setCargando(true)
    setAviso(null)
    try { await accion() } catch (e) { setAviso({ texto: e.message, error: true }) }
    await refrescar()
    setCargando(false)
  }

  const pendiente = Boolean(caso?.analisis && caso.analisis.estado !== 'completo')
  const modo = pendiente ? 'aclarar' : ajustando ? 'ajustar' : 'nuevo'

  const analizar = (evento) => {
    evento.preventDefault()
    const formulario = new FormData()
    formulario.append('descripcion', texto)
    if (imagen) formulario.append('imagen', imagen)
    if (modo !== 'nuevo') formulario.append('caso_id', caso.id)   // aclaracion o ajuste del mismo caso
    ejecutar(async () => {
      setCaso(await api.analizar(formulario))
      setTexto('')
      setImagen(null)
      setClaveArchivo((k) => k + 1)
      setAjustando(false)
    })
  }

  const subir = (evento) => {
    const archivo = evento.target.files[0]
    if (!archivo) return
    const formulario = new FormData()
    formulario.append('archivo', archivo)
    ejecutar(async () => setAviso({ texto: (await api.subir(formulario)).mensaje, error: false }))
    evento.target.value = ''
  }

  const nuevo = () => {
    setCaso(null); setAviso(null); setTexto(''); setImagen(null); setAjustando(false); setClaveArchivo((k) => k + 1)
  }
  const acciones = { ejecutar, setCaso, setAviso }

  return (
    <div className="app">
      <Sidebar casos={casos} caso={caso} documentos={documentos} conectado={conectado}
        onNuevo={nuevo} onSubir={subir}
        totalLugares={totalLugares}
        onAbrir={(id) => { setAjustando(false); ejecutar(async () => setCaso(await api.caso(id))) }} />

      <main className="principal">
        <div className="contenido">
          <Hero compacto={Boolean(caso)} />
          {aviso && (
            <p className={`banner ${aviso.error ? 'banner-error' : ''}`} role={aviso.error ? 'alert' : 'status'}>
              {aviso.texto}
            </p>
          )}
          <div className="tablero">
            <Formulario texto={texto} setTexto={setTexto} imagen={imagen} setImagen={setImagen}
              claveArchivo={claveArchivo} cargando={cargando} modo={modo} onEnviar={analizar} />
            <Recorrido key={caso?.id ?? 'nuevo'} caso={caso} cargando={cargando} {...acciones}
              onAjustar={() => { setAjustando(true); document.getElementById('descripcion')?.focus() }} />
          </div>
          {caso?.recomendacion && <Chat key={`chat-${caso.id}`} caso={caso} cargando={cargando} {...acciones} />}
          {caso && <Detalle caso={caso} />}
          <footer className="pie">
            Mapas © colaboradores de OpenStreetMap · Proyecto académico, UNIMINUTO
          </footer>
        </div>
      </main>
    </div>
  )
}
