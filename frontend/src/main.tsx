import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app';
import './styles/wireframe.css';
import './styles/app.css';

const container = document.getElementById('root');
if (container === null) {
  throw new Error('The page is missing its #root element.');
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
