import { useId } from 'react'

export function BrandGlyph({ className = '' }: { className?: string }) {
  const uid = useId().replace(/:/g, '')
  const bg = 'bg-' + uid
  const sun = 'sun-' + uid
  const clip = 'clip-' + uid
  return (
    <svg viewBox="0 0 36 36" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={bg} x1="4" y1="3" x2="31" y2="34" gradientUnits="userSpaceOnUse">
          <stop stopColor="#244a3e" />
          <stop offset="1" stopColor="#10261f" />
        </linearGradient>
        <radialGradient id={sun} cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(18 15) rotate(90) scale(11)">
          <stop stopColor="#ffe6ae" />
          <stop offset="0.55" stopColor="#f5b652" />
          <stop offset="1" stopColor="#e77d4f" />
        </radialGradient>
        <clipPath id={clip}><rect x="2" y="2" width="32" height="32" rx="11" /></clipPath>
      </defs>
      <rect x="2" y="2" width="32" height="32" rx="11" fill={`url(#${bg})`} />
      <g clipPath={`url(#${clip})`}>
        <circle cx="18" cy="15.5" r="10" fill={`url(#${sun})`} />
        <path d="M1 25.2C7.2 21.7 11.6 27.6 18.2 25.4C24.2 23.4 28.8 21.2 35 24.2V36H1Z" fill="#f8eedb" />
        <path d="M1 29.2C8.4 26.2 14 30.6 20.2 28.8C26.2 27 30.6 25.7 35 28V36H1Z" fill="#e8a348" fillOpacity="0.75" />
        <path d="M1 32.6C8 30.6 15.6 34.1 22 32.3C27.5 30.8 31.5 30.7 35 32V36H1Z" fill="#183b31" fillOpacity="0.6" />
        <circle cx="18" cy="15.5" r="10" fill="none" stroke="#fff4df" strokeOpacity="0.4" strokeWidth="0.7" />
      </g>
    </svg>
  )
}
