import React from 'react';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import App from '../../App';
import { useCorridorStore } from '../../stores/useCorridorStore';

const stripMotionProps = ({ whileHover, whileTap, animate, initial, exit, transition, layout, ...rest }: any) => rest;

vi.mock('framer-motion', async () => {
  const actual = await vi.importActual<typeof import('framer-motion')>('framer-motion');

  const motion = new Proxy(
    {},
    {
      get: (_target, key) => {
        if (typeof key !== 'string') return undefined;
        return ({ children, ...props }: any) => React.createElement(key, stripMotionProps(props), children);
      },
    },
  ) as any;

  return {
    ...actual,
    motion,
    AnimatePresence: ({ children }: any) => <>{children}</>,
  };
});

vi.mock('../../components/MapLayout', () => ({
  MapLayout: () => <div data-testid="map-layout">Map Layout</div>,
}));

vi.mock('../../components/landing/LaunchOverlay', () => ({
  LaunchOverlay: ({ onComplete }: any) => {
    React.useEffect(() => {
      onComplete();
    }, [onComplete]);
    return <div data-testid="launch-overlay" />;
  },
}));

class MockWebSocket {
  onmessage: ((event: { data: string }) => void) | null = null;
  constructor() {}
  close() {}
  send() {}
}

describe('App', () => {
  beforeEach(() => {
    vi.stubGlobal('WebSocket', MockWebSocket as any);
    useCorridorStore.getState().reset();
    window.localStorage.removeItem('axiom_phase');
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders the hero landing view', () => {
    render(<App />);

    expect(screen.getByText('AXIOM Urban')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /DASHBOARD/i })).toBeInTheDocument();
  });

  it('transitions to dashboard after launch animation', async () => {
    render(<App />);

    const launchButton = screen.getByRole('button', { name: /DASHBOARD/i });
    await act(async () => {
      fireEvent.click(launchButton);
    });

    expect(screen.getByTestId('map-layout')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Scenario Input')).toBeInTheDocument();
      expect(screen.getByText('AXIOM Thinking')).toBeInTheDocument();
    });
  });
});
