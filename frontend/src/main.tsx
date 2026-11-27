import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';
import { Home } from './pages/Home';
import { Join } from './pages/Join';
import { Roles } from './pages/Roles';
import { RoomPage } from './pages/Room';
import { Rules } from './pages/Rules';
import { Start } from './pages/Start';
import { useRoute } from './router';
import { ToastHost } from './ui';

function App() {
  const route = useRoute();
  let page;
  switch (route.name) {
    case 'start': page = <Start />; break;
    case 'roles': page = <Roles />; break;
    case 'rules': page = <Rules />; break;
    case 'join': page = <Join key={route.code} code={route.code} />; break;
    case 'room': page = <RoomPage key={route.code} code={route.code} />; break;
    default: page = <Home />;
  }
  return (<>{page}<ToastHost /></>);
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
