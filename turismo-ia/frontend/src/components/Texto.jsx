// Muestra el texto del modelo: convierte **negrita** y listas con guiones
export default function Texto({ children }) {
  const texto = String(children).replace(/\s-\s(?=\*\*)/g, '\n- ')   // "- **x**" en una sola linea
  return texto
    .split('\n')
    .filter((linea) => linea.trim())
    .map((linea, i) => {
      const esLista = /^\s*[-*]\s+/.test(linea)
      const limpio = linea.replace(/^\s*[-*]\s+/, '')
      const partes = limpio.split(/\*\*(.+?)\*\*/g)       // los indices impares van en negrita
      const contenido = partes.map((p, j) => (j % 2 ? <strong key={j}>{p}</strong> : p))
      return <p key={i} className={esLista ? 'vineta' : ''}>{contenido}</p>
    })
}
