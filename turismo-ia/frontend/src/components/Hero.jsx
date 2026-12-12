// Banner principal. Cuando ya hay un caso abierto se muestra en version compacta.
function Paisaje() {
  return (
    <svg viewBox="0 0 560 320" role="img"
         aria-label="Los cerros orientales de Bogotá con el santuario de Monserrate y el teleférico">
      <circle cx="450" cy="78" r="56" fill="#F2B84B" opacity=".15" />
      <circle cx="450" cy="78" r="34" fill="#F2B84B" />
      {/* cerros: de atras hacia adelante */}
      <path d="M-1400 262 L-330 232 L-220 250 L-110 214 L0 236 L70 196 L140 214 L210 160 L290 186 L370 130 L450 162 L560 112 V320 H-1400Z" fill="#2A6B5E" />
      <path d="M-1400 286 L-340 262 L-230 276 L-120 246 L0 258 L80 232 L160 248 L240 196 L310 176 L380 120 L450 168 L560 140 V320 H-1400Z" fill="#1B5046" />
      <path d="M-1400 306 L-330 292 L-200 300 L-90 284 L0 292 L100 270 L200 284 L300 254 L400 278 L560 248 V320 H-1400Z" fill="#0B2621" />
      {/* santuario de Monserrate */}
      <g transform="translate(367 101)">
        <rect x="0" y="9" width="26" height="12" fill="#F4EFE6" />
        <rect x="9" y="-1" width="8" height="12" fill="#F4EFE6" />
        <polygon points="7,-1 13,-9 19,-1" fill="#B4452B" />
        <polygon points="-2,9 13,3 28,9" fill="#B4452B" />
      </g>
      {/* cable y postes del teleferico */}
      <line x1="150" y1="248" x2="372" y2="116" stroke="#fff" strokeOpacity=".7" strokeWidth="1.5" />
      <line x1="226" y1="203" x2="226" y2="222" stroke="#fff" strokeOpacity=".5" strokeWidth="2" />
      <line x1="300" y1="159" x2="300" y2="180" stroke="#fff" strokeOpacity=".5" strokeWidth="2" />
      {/* la cabina sube y baja despacio (ver .cabina en styles.css) */}
      <g className="cabina">
        <line x1="150" y1="248" x2="150" y2="254" stroke="#fff" strokeWidth="1.5" />
        <rect x="142" y="254" width="16" height="11" rx="3" fill="#B4452B" />
        <rect x="145" y="257" width="10" height="4" rx="1" fill="#F4EFE6" />
      </g>
      {/* edificios de ladrillo de la ciudad */}
      <g fill="#B4452B">
        <rect x="-150" y="296" width="22" height="24" /><rect x="-100" y="290" width="26" height="30" />
        <rect x="-40" y="292" width="22" height="28" /><rect x="14" y="286" width="24" height="34" />
        <rect x="64" y="292" width="26" height="28" />
        <rect x="118" y="288" width="22" height="32" />
      </g>
      <g fill="#8F3320">
        <rect x="40" y="276" width="20" height="44" />
        <rect x="92" y="282" width="24" height="38" />
        <rect x="142" y="294" width="28" height="26" />
      </g>
      <g fill="#F2B84B" opacity=".85">
        <rect x="19" y="292" width="3" height="3" /><rect x="28" y="292" width="3" height="3" />
        <rect x="19" y="302" width="3" height="3" /><rect x="45" y="284" width="3" height="3" />
        <rect x="52" y="296" width="3" height="3" /><rect x="97" y="290" width="3" height="3" />
        <rect x="106" y="302" width="3" height="3" /><rect x="123" y="296" width="3" height="3" />
      </g>
    </svg>
  )
}

export default function Hero({ compacto }) {
  if (compacto) {
    return (
      <header className="hero hero-compacto">
        <h1>Recorramos Bogotá juntos</h1>
        <p>Tu itinerario, con lugares reales de la ciudad.</p>
      </header>
    )
  }
  return (
    <header className="hero">
      <div className="hero-texto">
        <h1>Recorramos Bogotá juntos.</h1>
        <p>Cuéntanos qué te gusta, cuánto tiempo y dinero tienes y desde dónde sales.
          Armamos un itinerario con lugares reales de la ciudad.</p>
        <ul className="hero-etiquetas">
          <li>Entiende texto y fotos</li>
          <li>Usa tus documentos</li>
          <li>Mapa de OpenStreetMap</li>
        </ul>
      </div>
      <div className="hero-arte"><Paisaje /></div>
    </header>
  )
}
