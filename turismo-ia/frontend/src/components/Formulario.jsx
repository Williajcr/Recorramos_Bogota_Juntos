// Formulario: texto del usuario y foto opcional
export default function Formulario({ texto, setTexto, imagen, setImagen, claveArchivo, cargando, modo, onEnviar }) {
  const textos = {
    nuevo: ['Cuéntanos tu plan', 'Intereses, presupuesto, horas disponibles y el lugar desde donde sales.', 'Armar mi itinerario',
      'Ej. Me gustan los museos y la historia. Tengo 50.000 pesos y 6 horas. Salgo desde La Candelaria.'],
    aclarar: ['Responde las preguntas', 'Tu respuesta se suma a la solicitud anterior.', 'Enviar respuesta', ''],
    ajustar: ['Ajusta tu itinerario', 'Cuéntanos qué cambiar: agregar un tipo de lugar, otro presupuesto, más horas…', 'Actualizar itinerario',
      'Ej. Agrega un restaurante y un parque de diversiones. Mi presupuesto sube a 200.000.'],
  }
  const [titulo, ayuda, boton, ejemplo] = textos[modo]
  return (
    <form className="panel formulario" onSubmit={onEnviar}>
      <h2>{titulo}</h2>
      <p className="ayuda">{ayuda}</p>

      <label htmlFor="descripcion">Tu mensaje</label>
      <textarea id="descripcion" rows="6" required minLength="3" maxLength="2000" value={texto}
        placeholder={ejemplo}
        onChange={(e) => setTexto(e.target.value)} />

      <label>Foto del lugar (opcional)</label>
      <div className="subida">
        <span>{imagen ? imagen.name : 'Agregar una foto JPG, PNG o WEBP'}</span>
        <input key={claveArchivo} type="file" accept="image/jpeg,image/png,image/webp"
          aria-label="Foto del lugar" onChange={(e) => setImagen(e.target.files[0] || null)} />
      </div>

      <button className="btn-primario" disabled={cargando}>
        {cargando ? 'Armando…' : boton}
      </button>
    </form>
  )
}
