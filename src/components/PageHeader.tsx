import type { ReactNode } from 'react'

export function PageHeader({ eyebrow, title, subtitle, actions }: { eyebrow: ReactNode; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-head rise" style={{ '--enter-delay': '20ms' } as React.CSSProperties}>
      <div className="page-head__copy">
        <div className="eyebrow">{eyebrow}</div>
        <h1 className="page-head__title display-serif">{title}</h1>
        {subtitle ? <p className="page-head__subtitle">{subtitle}</p> : null}
      </div>
      {actions ? <div className="page-head__actions">{actions}</div> : null}
    </header>
  )
}
