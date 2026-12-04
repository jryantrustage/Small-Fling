import React from 'react';
import ReactDoM from 'react-dom/client';
import { App } from './App';
import './styles.css';

const rootElement = document.getElementById('root');
if (rootElement) {
  ReactDoM.createRoot(rootElement).render(
    <React.strictMode>
      <App />
    </React.strictMode>,
  );
}
