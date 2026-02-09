import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { ReportPanel } from '../../../components/dashboard/ReportPanel';
import { useCorridorStore } from '../../../stores/useCorridorStore';

vi.mock('../../../stores/useCorridorStore');
vi.mock('framer-motion', async () => {
  const actual = await vi.importActual<typeof import('framer-motion')>('framer-motion');
  return {
    ...actual,
    motion: new Proxy({}, {
      get: (_target, key) => {
        if (typeof key !== 'string') return undefined;
        return ({ children, ...props }: any) => React.createElement(key, props, children);
      },
    }),
    AnimatePresence: ({ children }: any) => <>{children}</>,
  };
});

describe('ReportPanel batch aggregate view', () => {
  const setBeforeAfterMode = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    (useCorridorStore as any).mockReturnValue({
      reportData: {
        recommendation_sets: { balanced: [] },
        impact_summary: {},
      },
      reportMeta: {
        compliance_score: 82,
        summary: 'Synthetic summary',
      },
      activeJobId: 'job-1',
      batchAggregateReportData: {
        point_count: 2,
        summary: 'Completed 2/2 selected locations.',
        metrics: {
          delay_reduction_pct: 14.5,
          accident_reduction_pct: 9.2,
          queue_reduction_pct: 18.1,
          throughput_gain_pct: 11.4,
        },
        periodic_traffic_generators: ['School-zone surges'],
        point_reports: [
          { point_index: 0, job_id: 'job-1', location_label: 'J1', report_data: {}, report_meta: { compliance_score: 81 } },
          { point_index: 1, job_id: 'job-2', location_label: 'J2', report_data: {}, report_meta: { compliance_score: 84 } },
        ],
      },
      analysisStatus: 'completed',
      beforeAfterMode: 'before',
      setBeforeAfterMode,
    });
  });

  it('renders aggregate and per-point tabs', async () => {
    render(<ReportPanel />);
    await waitFor(() => {
      expect(screen.getByText('Multi-Location Summary')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: 'Aggregate' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'J1' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'J1' }));
    expect(screen.getByText('J1 Snapshot')).toBeInTheDocument();
  });
});
