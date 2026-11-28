import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './tema/tema.css';
import { App } from './App';

const contenedor = document.getElementById('root');
if (!contenedor) {
  throw new Error('No se encontró el contenedor #root en index.html');
}

createRoot(contenedor).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
