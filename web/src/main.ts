import { mount } from 'svelte';
import App from './App.svelte';
import './styles/tokens.css';
import './styles/controls.css';
import './styles/shell.css';
import './styles/clients.css';
import './styles/clientHead.css';
import './styles/power.css';
import './styles/schedules.css';
import './styles/modals.css';
import './styles/runLog.css';
import './styles/video.css';
import './styles/stage.css';
import './styles/calendar.css';
import './styles/calendarMonth.css';
import './styles/calendarDayPanel.css';
import './styles/calendarItem.css';
import './styles/calendarFilters.css';
import './styles/appSettings.css';
import './styles/links.css';
import './styles/backups.css';
import './styles/banners.css';
import './styles/notes.css';
import './styles/rowSize.css';
import './styles/gripDots.css';
import './styles/login.css';
import './styles/tour.css';
import './styles/headings.css';
import './styles/phone.css';
import './styles/updateCard.css';
import './styles/errorBarSpace.css';

const target = document.getElementById('app');
if (target === null) {
  throw new Error('index.html has no #app element');
}

export default mount(App, { target });
