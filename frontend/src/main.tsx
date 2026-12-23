import { createRoot } from 'react-dom/client'
import { App } from './app/app'
import './index.css'
import { applyTheme } from './lib/telegram'

applyTheme()
const root = document.getElementById('root')
if (root) createRoot(root).render(<App />)
