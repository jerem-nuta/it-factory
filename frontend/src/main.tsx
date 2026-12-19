// The interface of IT Factory. The server decides everything: what is hidden here is refused there too.
import { createRoot } from 'react-dom/client';
import { App } from './app/App';

createRoot(document.getElementById('app')!).render(<App />);
