import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ExtensionProvider } from '@looker/extension-sdk-react'
import './index.css'
import App from './App.jsx'

let rootElement = document.getElementById('root')
if (!rootElement) {
  rootElement = document.createElement('div')
  rootElement.id = 'root'
  document.body.appendChild(rootElement)
}

const isLooker = import.meta.env.VITE_TARGET === 'looker';

const AppRoot = isLooker ? (
  <ExtensionProvider>
    <App />
  </ExtensionProvider>
) : (
  <App />
);

createRoot(rootElement).render(
  <StrictMode>
    {AppRoot}
  </StrictMode>,
)
