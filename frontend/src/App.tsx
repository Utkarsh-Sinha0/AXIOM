import React from 'react';
import { UnifiedDashboardApp } from './app/UnifiedDashboardApp';
import ClassicDashboardApp from './app/legacy/ClassicDashboardApp';

type DashboardMode = 'unified' | 'classic';

const resolveMode = (): DashboardMode => {
  const params = new URLSearchParams(window.location.search);
  const mode = params.get('mode');
  if (mode === 'classic') {
    return 'classic';
  }
  return 'unified';
};

function App() {
  const [mode, setMode] = React.useState<DashboardMode>(() => resolveMode());

  React.useEffect(() => {
    const onPopState = () => {
      setMode(resolveMode());
    };

    window.addEventListener('popstate', onPopState);
    return () => {
      window.removeEventListener('popstate', onPopState);
    };
  }, []);

  if (mode === 'classic') {
    return <ClassicDashboardApp />;
  }

  return <UnifiedDashboardApp />;
}

export default App;
