
import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';

function removeTrackingParameter() {
  const url = new URL(window.location.href);

  if (url.searchParams.has('utm_source')) {
    url.searchParams.delete('utm_source');

    window.history.replaceState(
      {},
      '',
      url.pathname + url.search + url.hash
    );
  }
}

removeTrackingParameter();

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
