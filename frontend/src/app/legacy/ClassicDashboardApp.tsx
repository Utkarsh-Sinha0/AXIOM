import React from 'react';
import { NavigationBar } from '../../components/dashboard/NavigationBar';
import { DashboardShell } from '../../components/dashboard/DashboardShell';
import { MapLayout } from '../../components/MapLayout';
import { useAnalysisJobSync } from '../../hooks/useAnalysisJobSync';

const ClassicDashboardApp: React.FC = () => {
  useAnalysisJobSync();

  return (
    <div className="min-h-screen w-screen bg-background text-text_main font-sans">
      <NavigationBar
        liveAnalysisActive={true}
        userName="Traffic Engineer"
        notificationCount={0}
      />
      <main className="relative h-screen w-screen overflow-hidden pt-16">
        <MapLayout />
        <DashboardShell launching={false} />
        <div className="absolute left-1/2 top-24 -translate-x-1/2 z-30 surface-panel px-4 py-2 text-xs text-slate-700">
          Classic mode fallback is active (`?mode=classic`).
        </div>
      </main>
    </div>
  );
};

export default ClassicDashboardApp;
