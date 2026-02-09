import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MapControls } from '../../../components/dashboard/MapControls';
import { useCorridorStore } from '../../../stores/useCorridorStore';

vi.mock('../../../stores/useCorridorStore');

describe('Dashboard MapControls', () => {
  const setMapStyleMode = vi.fn();
  const setMapDimensionMode = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    (useCorridorStore as any).mockReturnValue({
      mapStyleMode: 'light',
      setMapStyleMode,
      mapDimensionMode: '3d',
      setMapDimensionMode,
    });
  });

  it('renders style and dimension toggles', () => {
    render(<MapControls />);
    expect(screen.getByRole('button', { name: 'Light 3D' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Satellite' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '2D' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '3D' })).toBeInTheDocument();
  });

  it('calls setters when toggles are clicked', () => {
    render(<MapControls />);
    fireEvent.click(screen.getByRole('button', { name: 'Satellite' }));
    fireEvent.click(screen.getByRole('button', { name: '2D' }));
    expect(setMapStyleMode).toHaveBeenCalledWith('satellite');
    expect(setMapDimensionMode).toHaveBeenCalledWith('2d');
  });
});
