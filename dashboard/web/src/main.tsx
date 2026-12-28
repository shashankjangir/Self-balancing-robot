import '@astryxdesign/core/reset.css';
import '@astryxdesign/core/astryx.css';
import './style.css';
import {defineTheme, Theme} from '@astryxdesign/core/theme';
import {createRoot} from 'react-dom/client';
import {App} from './App';
import {defaultThemeSlug, themes} from './astryx-themes';

const bench = defineTheme({
  name: 'bench',
  extends: themes[defaultThemeSlug],
  tokens: {
    '--color-accent': '#17324d',
    '--color-text-primary': '#14212e',
    '--color-text-secondary': '#4a5b6b',
    '--color-background-body': '#e6ecf1',
    '--color-background-muted': '#eef2f6',
    '--color-border': '#d3dce4',
    '--color-border-control': '#8595a4',
  },
});

createRoot(document.getElementById('root')!).render(
  <Theme theme={bench} mode="light">
    <App />
  </Theme>,
);
