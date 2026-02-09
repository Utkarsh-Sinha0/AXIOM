import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MapLayout } from '../../components/MapLayout'
import { useCorridorStore } from '../../stores/useCorridorStore'

// Mock the store
vi.mock('../../stores/useCorridorStore')

const mockFetch = vi.fn()
vi.stubGlobal('fetch', mockFetch)

// Mock mapbox-gl
vi.mock('mapbox-gl', () => ({
  Map: vi.fn().mockImplementation(() => ({
    addControl: vi.fn(),
    removeControl: vi.fn(),
    on: vi.fn(),
    off: vi.fn(),
    getContainer: vi.fn(() => document.createElement('div')),
  })),
  NavigationControl: vi.fn(),
}))

// Mock react-map-gl/mapbox with proper exports
vi.mock('react-map-gl/mapbox', () => ({
  default: vi.fn().mockImplementation(({ children }) => (
    <div data-testid="map-container">
      {children}
    </div>
  )),
  Map: vi.fn().mockImplementation(({ children }) => (
    <div data-testid="map-container">
      {children}
    </div>
  )),
  NavigationControl: vi.fn().mockImplementation(() => (
    <div data-testid="navigation-control" />
  )),
  Source: vi.fn().mockImplementation(({ children }) => (
    <div data-testid="source">{children}</div>
  )),
  Layer: vi.fn().mockImplementation(() => (
    <div data-testid="layer" />
  )),
  Marker: vi.fn().mockImplementation(({ children }) => (
    <div data-testid="marker">{children}</div>
  )),
  Popup: vi.fn().mockImplementation(({ children }) => (
    <div data-testid="popup">{children}</div>
  )),
}))

describe('MapLayout', () => {
  const mockFetchCorridorData = vi.fn()
  const mockSetSelectedPoint = vi.fn()
  const mockSetSelectedPoints = vi.fn()
  const mockSetSelectedPointMeta = vi.fn()
  const mockSetSelectionMode = vi.fn()
  const mockSetAnalysisError = vi.fn()
  const mockSetBeforeAfterMode = vi.fn()
  const mockSetMapStyleMode = vi.fn()
  const mockSetMapSearchTarget = vi.fn()
  const mockStore = {
    corridorGeoJSON: null as any,
    fetchCorridorData: mockFetchCorridorData,
    activeJobId: null as string | null,
    selectionMode: null as 'single' | 'multi' | null,
    selectedPoint: null as { lat: number; lng: number } | null,
    selectedPoints: [] as Array<{ lat: number; lng: number }>,
    selectedPointMeta: [] as any[],
    setSelectedPoint: mockSetSelectedPoint,
    setSelectedPoints: mockSetSelectedPoints,
    setSelectedPointMeta: mockSetSelectedPointMeta,
    setSelectionMode: mockSetSelectionMode,
    setAnalysisError: mockSetAnalysisError,
    analysisRadius: 500,
    reportData: null as any,
    beforeAfterMode: 'before' as const,
    setBeforeAfterMode: mockSetBeforeAfterMode,
    mapStyleMode: 'light' as const,
    setMapStyleMode: mockSetMapStyleMode,
    mapDimensionMode: '3d' as const,
    mapSearchTarget: null as { lat: number; lng: number; zoom?: number } | null,
    setMapSearchTarget: mockSetMapSearchTarget,
  }

  beforeEach(() => {
    vi.clearAllMocks()
    ;(useCorridorStore as any).mockReturnValue(mockStore)
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => ({ token: 'test-token', available: true }),
    })
  })

  afterEach(() => {
    mockFetch.mockReset()
  })

  const renderMapLayout = async () => {
    render(<MapLayout />)
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByTestId('map-container')).toBeInTheDocument()
    })
  }

  it('renders map container', async () => {
    await renderMapLayout()
  })

  it('renders navigation control', async () => {
    await renderMapLayout()
    expect(screen.getByTestId('navigation-control')).toBeInTheDocument()
  })

  it('fetches corridor data when activeJobId exists and no geojson', async () => {
    mockStore.activeJobId = 'test-job-id'
    mockStore.corridorGeoJSON = null
    
    await renderMapLayout()
    
    await waitFor(() => {
      expect(mockFetchCorridorData).toHaveBeenCalledWith('test-job-id')
    })
  })

  it('does not fetch corridor data when geojson already exists', async () => {
    mockStore.activeJobId = 'test-job-id'
    mockStore.corridorGeoJSON = { type: 'FeatureCollection', features: [] }
    
    await renderMapLayout()
    
    expect(mockFetchCorridorData).not.toHaveBeenCalled()
  })

  it('does not fetch corridor data when no activeJobId', async () => {
    mockStore.activeJobId = null
    
    await renderMapLayout()
    
    expect(mockFetchCorridorData).not.toHaveBeenCalled()
  })

  it('renders vignette overlay', async () => {
    await renderMapLayout()
    
    // Use a simpler selector for the vignette overlay
    const vignette = document.querySelector('[class*="radial-gradient"]')
    expect(vignette).toBeInTheDocument()
  })

  it('handles empty corridor data gracefully', async () => {
    mockStore.corridorGeoJSON = { type: 'FeatureCollection', features: [] }
    
    await renderMapLayout()
    
    expect(screen.getByTestId('map-container')).toBeInTheDocument()
  })

  it('handles null corridor data gracefully', async () => {
    mockStore.corridorGeoJSON = null
    
    await renderMapLayout()
    
    expect(screen.getByTestId('map-container')).toBeInTheDocument()
  })

  it('handles fetch errors gracefully', async () => {
    mockStore.activeJobId = 'test-job-id'
    mockStore.corridorGeoJSON = null
    mockFetchCorridorData.mockRejectedValue(new Error('Network error'))
    
    // Suppress console error for this test
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    
    await renderMapLayout()
    
    await waitFor(() => {
      expect(mockFetchCorridorData).toHaveBeenCalledWith('test-job-id')
    })
    
    // Component should still render despite fetch error
    expect(screen.getByTestId('map-container')).toBeInTheDocument()
    
    consoleSpy.mockRestore()
  })
})
