import React from 'react'
import ReactDOM from 'react-dom/client'
import 'katex/dist/katex.min.css'
import './styles.css'
import App from './App.jsx'
import { SourcesPage } from './Included.jsx'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    {window.location.pathname.replace(/\/+$/, '') === '/sources' ? <SourcesPage /> : <App />}
  </React.StrictMode>
)
