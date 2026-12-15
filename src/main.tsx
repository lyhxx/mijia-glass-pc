import { createRoot } from 'react-dom/client'
import '@fontsource-variable/fraunces/opsz.css'
import '@fontsource-variable/figtree/index.css'
import '@fontsource-variable/noto-serif-sc/index.css'
import '@fontsource-variable/noto-sans-sc/index.css'
import './index.css'
import App from './App'

createRoot(document.getElementById('root')!).render(<App />)
