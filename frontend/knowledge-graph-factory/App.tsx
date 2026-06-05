
import React from 'react';
import Layout from './components/Layout';
import 'reactflow/dist/style.css';
import './index.css';


function App() {
  const screenshotMode = import.meta.env.VITE_SCREENSHOT_MODE === '1'
    || new URLSearchParams(window.location.search).has('screenshot');

  return (
    <div className={`kg-app${screenshotMode ? ' kg-screenshot-mode' : ''}`}>
      <Layout />
    </div>
  );
}

export default App;
