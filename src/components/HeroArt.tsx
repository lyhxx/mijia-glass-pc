export function HeroArt() {
  return (
    <div className="hero-art" aria-hidden="true">
      <svg viewBox="0 0 600 340" preserveAspectRatio="xMidYMax slice" className="hero-art__svg">
        <defs>
          <linearGradient id="h-room" x1="120" y1="0" x2="520" y2="340" gradientUnits="userSpaceOnUse">
            <stop stopColor="#f9e9cd" /><stop offset="0.55" stopColor="#f1d2a7" /><stop offset="1" stopColor="#e3b17e" />
          </linearGradient>
          <linearGradient id="h-sky" x1="410" y1="30" x2="410" y2="292" gradientUnits="userSpaceOnUse">
            <stop stopColor="#fde9bf" /><stop offset="0.5" stopColor="#f8c783" /><stop offset="1" stopColor="#e99a6e" />
          </linearGradient>
          <radialGradient id="h-sun" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(442 144) rotate(90) scale(68)">
            <stop stopColor="#fff6d9" /><stop offset="0.5" stopColor="#ffd48d" /><stop offset="1" stopColor="#f4ae64" stopOpacity="0.6" />
          </radialGradient>
          <linearGradient id="h-floor" x1="300" y1="288" x2="360" y2="340" gradientUnits="userSpaceOnUse">
            <stop stopColor="#d4a374" /><stop offset="1" stopColor="#ad7d56" />
          </linearGradient>
          <linearGradient id="h-shade" x1="241" y1="128" x2="241" y2="174" gradientUnits="userSpaceOnUse">
            <stop stopColor="#ffd996" /><stop offset="1" stopColor="#d98b4b" />
          </linearGradient>
          <radialGradient id="h-glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(241 180) rotate(90) scale(80)">
            <stop stopColor="#ffe4a4" stopOpacity="0.7" /><stop offset="1" stopColor="#ffe4a4" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="h-curtain" x1="270" y1="30" x2="245" y2="300" gradientUnits="userSpaceOnUse">
            <stop stopColor="#fff7e6" stopOpacity="0.95" /><stop offset="1" stopColor="#f5dab1" stopOpacity="0.6" />
          </linearGradient>
          <linearGradient id="h-sofa" x1="390" y1="200" x2="400" y2="296" gradientUnits="userSpaceOnUse">
            <stop stopColor="#6f9180" /><stop offset="1" stopColor="#496c5d" />
          </linearGradient>
          <clipPath id="h-window-clip">
            <path d="M282 292V162a128 128 0 0 1 256 0v130Z" />
          </clipPath>
          <clipPath id="h-arch-clip">
            <rect x="0" y="0" width="600" height="340" rx="0" />
          </clipPath>
        </defs>

        <g clipPath="url(#h-arch-clip)">
          <rect width="600" height="340" fill="url(#h-room)" />
          <path d="M0 0H210C170 90 170 200 190 300H0Z" fill="#fff4dd" opacity="0.22" />

          {/* Window glass */}
          <g clipPath="url(#h-window-clip)">
            <rect x="270" y="20" width="286" height="280" fill="url(#h-sky)" />
            <circle cx="444" cy="144" r="72" fill="url(#h-sun)" className="hero-art__sun" />
            <ellipse cx="332" cy="96" rx="58" ry="12" fill="#fff6e0" opacity="0.48" />
            <ellipse cx="308" cy="112" rx="38" ry="9" fill="#fff6e0" opacity="0.34" />
            <path d="M250 258C310 230 356 244 402 260C452 238 504 238 570 266V330H250Z" fill="#c68f67" opacity="0.5" />
            <path d="M250 281C330 252 388 270 446 281C500 271 540 264 574 276V330H250Z" fill="#9a6e5b" opacity="0.46" />
            <path d="M282 292V162a128 128 0 0 1 256 0v130" fill="none" stroke="#75533b" strokeWidth="8" />
            <path d="M356 40V292M464 44V292" stroke="#75533b" strokeWidth="5" />
            <path d="M282 218H538" stroke="#75533b" strokeWidth="5" />
            <path d="M295 165a115 115 0 0 1 216-38" fill="none" stroke="#fff2d9" strokeWidth="2" opacity="0.35" />
          </g>
          <path d="M274 292V162a136 136 0 0 1 272 0v130Z" fill="none" stroke="#8b664a" strokeOpacity="0.32" strokeWidth="1.5" />

          {/* Curtain */}
          <path d="M224 22C250 50 260 104 256 170C252 222 246 264 236 304H196C204 244 204 166 210 102C213 60 215 36 224 22Z" fill="url(#h-curtain)" />
          <path d="M231 48C239 100 238 182 223 290M218 56C224 122 222 196 212 270" stroke="#c9a274" strokeWidth="1.2" opacity="0.45" fill="none" />

          {/* Floor */}
          <rect x="0" y="288" width="600" height="52" fill="url(#h-floor)" />
          <path d="M0 288H600" stroke="#8e6747" strokeOpacity="0.28" />
          <path d="M300 300L506 292L580 332L322 340Z" fill="#ffe6b3" opacity="0.28" />
          <ellipse cx="388" cy="333" rx="188" ry="22" fill="#f2cea3" opacity="0.5" />
          <ellipse cx="388" cy="333" rx="150" ry="14" fill="none" stroke="#fff1d5" strokeOpacity="0.32" strokeWidth="2" />

          {/* Floor lamp */}
          <circle cx="241" cy="180" r="84" fill="url(#h-glow)" />
          <path d="M241 174V298" stroke="#404a3d" strokeWidth="3.5" strokeLinecap="round" />
          <ellipse cx="241" cy="299" rx="25" ry="6" fill="#39453b" />
          <path d="M211 172L273 172L262 132H222Z" fill="url(#h-shade)" />
          <ellipse cx="242" cy="173" rx="30" ry="6" fill="#ffe4ac" opacity="0.8" />
          <path d="M222 134H262" stroke="#fff1cd" strokeOpacity="0.42" strokeWidth="1.4" />

          {/* Sofa / armchair */}
          <path d="M302 234C311 216 334 207 362 206H447C478 207 497 219 502 238L507 270H294Z" fill="#57786a" />
          <rect x="298" y="240" width="208" height="42" rx="20" fill="url(#h-sofa)" />
          <rect x="280" y="234" width="40" height="56" rx="18" fill="#46675a" />
          <rect x="484" y="234" width="38" height="56" rx="17" fill="#46675a" />
          <path d="M294 274H509" stroke="#304c40" strokeOpacity="0.55" strokeWidth="4" strokeLinecap="round" />
          <path d="M312 276V292M493 276V292" stroke="#344c40" strokeWidth="5" strokeLinecap="round" />
          <g transform="rotate(-9 342 238)">
            <rect x="314" y="214" width="58" height="50" rx="16" fill="#dd8d68" />
            <path d="M328 226H358M326 238H360M329 250H355" stroke="#f6d9bb" strokeOpacity="0.4" strokeWidth="3" strokeLinecap="round" />
          </g>
          <g transform="rotate(7 447 238)">
            <rect x="421" y="215" width="56" height="48" rx="16" fill="#efd5ae" />
            <path d="M430 226H468M429 238H469M432 250H466" stroke="#c49668" strokeOpacity="0.45" strokeWidth="3" strokeLinecap="round" />
          </g>
          <rect x="360" y="244" width="104" height="30" rx="15" fill="#83a290" opacity="0.55" />

          {/* Coffee table + little things */}
          <ellipse cx="396" cy="308" rx="84" ry="10" fill="#654835" opacity="0.42" />
          <ellipse cx="396" cy="300" rx="78" ry="11" fill="#8d5f40" />
          <ellipse cx="396" cy="297" rx="78" ry="10" fill="#a7734d" />
          <path d="M352 305V326M438 305V326" stroke="#6d4c35" strokeWidth="5" strokeLinecap="round" />
          <path d="M415 294C405 282 407 272 415 264C423 273 425 283 415 294Z" fill="#507762" />
          <path d="M415 294V270" stroke="#315445" strokeWidth="1.5" />
          <ellipse cx="384" cy="293" rx="20" ry="4.5" fill="#f1dfbf" opacity="0.9" />
          <ellipse cx="384" cy="290" rx="11" ry="3.5" fill="#d1815d" />

          {/* Plant */}
          <path d="M548 262C538 222 518 196 490 182C518 184 540 204 552 236Z" fill="#315f4f" />
          <path d="M556 262C558 216 568 184 588 164C580 196 574 228 562 264Z" fill="#3f735f" />
          <path d="M560 264C574 230 590 216 610 208C600 228 586 250 568 268Z" fill="#234c40" />
          <path d="M552 262C542 232 535 210 520 194M557 262C559 228 566 202 578 182M550 262C540 240 526 224 506 212" stroke="#8eb29d" strokeOpacity="0.32" strokeWidth="1.2" fill="none" />
          <path d="M530 264H584L575 304H541Z" fill="#c47758" />
          <rect x="525" y="257" width="64" height="12" rx="6" fill="#dd916f" />
          <path d="M531 270H583" stroke="#f2bb98" strokeOpacity="0.38" strokeWidth="2" />

          {/* Floating specks */}
          <circle cx="335" cy="133" r="2.1" fill="#fff4d6" opacity="0.7" />
          <circle cx="390" cy="86" r="1.5" fill="#fff4d6" opacity="0.55" />
          <circle cx="502" cy="118" r="1.8" fill="#fff4d6" opacity="0.6" />
          <circle cx="316" cy="176" r="1.4" fill="#fff4d6" opacity="0.45" />
          <circle cx="470" cy="196" r="1.2" fill="#fff4d6" opacity="0.5" />
        </g>
      </svg>
    </div>
  )
}
