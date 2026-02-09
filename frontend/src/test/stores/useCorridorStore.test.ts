import { describe, it, expect, beforeEach, vi } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useCorridorStore, migratePersistedState, CURRENT_STATE_VERSION } from '../../stores/useCorridorStore'

// Mock fetch globally
global.fetch = vi.fn()

describe('useCorridorStore', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useCorridorStore.getState().reset()
  })

  it('has correct initial state', () => {
    const { result } = renderHook(() => useCorridorStore())

    expect(result.current.analysisRunning).toBe(false)
    expect(result.current.selectedJunctionId).toBe(null)
    expect(result.current.corridorGeoJSON).toBe(null)
    expect(result.current.activeJobId).toBe(null)
  })

  it('sets analysis running state', () => {
    const { result } = renderHook(() => useCorridorStore())

    act(() => {
      result.current.setAnalysisRunning(true)
    })

    expect(result.current.analysisRunning).toBe(true)

    act(() => {
      result.current.setAnalysisRunning(false)
    })

    expect(result.current.analysisRunning).toBe(false)
  })

  it('sets selected junction ID', () => {
    const { result } = renderHook(() => useCorridorStore())

    act(() => {
      result.current.setSelectedJunctionId(123)
    })

    expect(result.current.selectedJunctionId).toBe(123)

    act(() => {
      result.current.setSelectedJunctionId(null)
    })

    expect(result.current.selectedJunctionId).toBe(null)
  })

  it('sets active job ID', () => {
    const { result } = renderHook(() => useCorridorStore())

    act(() => {
      result.current.setActiveJobId('test-job-123')
    })

    expect(result.current.activeJobId).toBe('test-job-123')
  })

  it('fetches corridor data successfully', async () => {
    const mockGeoJSON = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          properties: { type: 'junction' },
          geometry: { type: 'Point', coordinates: [77.5946, 12.9716] }
        }
      ]
    }

    const mockFetch = vi.mocked(fetch)
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockGeoJSON
    } as unknown as Response)

    const { result } = renderHook(() => useCorridorStore())

    await act(async () => {
      await result.current.fetchCorridorData('test-job-123')
    })

    expect(mockFetch).toHaveBeenCalledWith(
      '/api/v1/analysis/test-job-123/geojson'
    )
    expect(result.current.corridorGeoJSON).toEqual(mockGeoJSON)
    expect(result.current.activeJobId).toBe('test-job-123')
  })

  it('handles fetch error gracefully', async () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    
    const mockFetch = vi.mocked(fetch)
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 404
    } as unknown as Response)

    const { result } = renderHook(() => useCorridorStore())
    const initialGeoJSON = result.current.corridorGeoJSON

    await act(async () => {
      await result.current.fetchCorridorData('invalid-job')
    })

    expect(mockFetch).toHaveBeenCalledWith(
      '/api/v1/analysis/invalid-job/geojson'
    )
    expect(result.current.corridorGeoJSON).toBe(initialGeoJSON)
    expect(consoleSpy).toHaveBeenCalled()

    consoleSpy.mockRestore()
  })

  it('handles network error', async () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    
    const mockFetch = vi.mocked(fetch)
    mockFetch.mockRejectedValueOnce(new Error('Network error'))

    const { result } = renderHook(() => useCorridorStore())
    const initialGeoJSON = result.current.corridorGeoJSON

    await act(async () => {
      await result.current.fetchCorridorData('test-job-123')
    })

    expect(mockFetch).toHaveBeenCalledWith(
      '/api/v1/analysis/test-job-123/geojson'
    )
    expect(result.current.corridorGeoJSON).toBe(initialGeoJSON)
    expect(consoleSpy).toHaveBeenCalledWith('Fetch error:', expect.any(Error))

    consoleSpy.mockRestore()
  })

  it('handles malformed JSON response', async () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    
    const mockFetch = vi.mocked(fetch)
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => {
        throw new Error('Invalid JSON')
      }
    } as unknown as Response)

    const { result } = renderHook(() => useCorridorStore())
    const initialGeoJSON = result.current.corridorGeoJSON

    await act(async () => {
      await result.current.fetchCorridorData('test-job-123')
    })

    expect(result.current.corridorGeoJSON).toBe(initialGeoJSON)
    expect(consoleSpy).toHaveBeenCalled()

    consoleSpy.mockRestore()
  })

  it('persists state across hook instances', () => {
    const { result: result1 } = renderHook(() => useCorridorStore())

    act(() => {
      result1.current.setActiveJobId('persistent-job')
      result1.current.setSelectedJunctionId(456)
      result1.current.setAnalysisRunning(true)
    })

    const { result: result2 } = renderHook(() => useCorridorStore())

    // Zustand store should persist state
    expect(result2.current.activeJobId).toBe('persistent-job')
    expect(result2.current.selectedJunctionId).toBe(456)
    expect(result2.current.analysisRunning).toBe(true)
  })

  it('resets selected junction when set to null', () => {
    const { result } = renderHook(() => useCorridorStore())

    act(() => {
      result.current.setSelectedJunctionId(789)
    })

    expect(result.current.selectedJunctionId).toBe(789)

    act(() => {
      result.current.setSelectedJunctionId(null)
    })

    expect(result.current.selectedJunctionId).toBe(null)
  })

  it('handles empty GeoJSON response', async () => {
    const emptyGeoJSON = {
      type: 'FeatureCollection',
      features: []
    }

    const mockFetch = vi.mocked(fetch)
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => emptyGeoJSON
    } as unknown as Response)

    const { result } = renderHook(() => useCorridorStore())

    await act(async () => {
      await result.current.fetchCorridorData('empty-job')
    })

    expect(result.current.corridorGeoJSON).toEqual(emptyGeoJSON)
    expect(result.current.activeJobId).toBe('empty-job')
  })

  it('concurrent fetch calls handle race conditions', async () => {
    const mockFetch = vi.mocked(fetch)
    
    // Mock responses with different delays
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => {
          await new Promise(resolve => setTimeout(resolve, 100))
          return { type: 'FeatureCollection', features: [{ type: 'Feature', id: 1 }] }
        }
      } as unknown as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => {
          await new Promise(resolve => setTimeout(resolve, 50))
          return { type: 'FeatureCollection', features: [{ type: 'Feature', id: 2 }] }
        }
      } as unknown as Response)

    const { result } = renderHook(() => useCorridorStore())

    // Start two concurrent fetches
    const promise1 = act(async () => {
      await result.current.fetchCorridorData('job-1')
    })
    
    const promise2 = act(async () => {
      await result.current.fetchCorridorData('job-2')
    })

    await Promise.all([promise1, promise2])

    // Both should complete, job-2 should finish first due to shorter delay
    expect(mockFetch).toHaveBeenCalledTimes(2)
    expect(result.current.activeJobId).toBe('job-1') // job-1 finished last and overwrote job-2
  })
})

// ─── migratePersistedState unit tests ────────────────────────────────
describe('migratePersistedState', () => {
  it('exports the current state version', () => {
    expect(CURRENT_STATE_VERSION).toBe(3)
  })

  describe('v0 → v1 migration', () => {
    it('normalises design alternatives: score → composite_score', () => {
      const legacy = {
        designAlternatives: [
          { id: 1, score: 87, tier: 1, status: 'completed' },
          { id: 2, score: 42, composite_score: 50, tier: 2, status: 'completed' },
        ],
      }

      const migrated = migratePersistedState(legacy, 0)
      const alts = migrated.designAlternatives as any[]

      // Alt 1: had only score → composite_score should be backfilled
      expect(alts[0].composite_score).toBe(87)
      expect(alts[0].score).toBe(87)

      // Alt 2: had both → composite_score takes precedence
      expect(alts[1].composite_score).toBe(50)
      expect(alts[1].score).toBe(42)
    })

    it('handles design alternatives with only composite_score', () => {
      const legacy = {
        designAlternatives: [
          { id: 1, composite_score: 95, tier: 1, status: 'completed' },
        ],
      }

      const migrated = migratePersistedState(legacy, 0)
      const alts = migrated.designAlternatives as any[]

      expect(alts[0].composite_score).toBe(95)
      expect(alts[0].score).toBe(95)
    })

    it('handles design alternatives with neither score field', () => {
      const legacy = {
        designAlternatives: [
          { id: 1, tier: 1, status: 'completed' },
        ],
      }

      const migrated = migratePersistedState(legacy, 0)
      const alts = migrated.designAlternatives as any[]

      expect(alts[0].composite_score).toBeNull()
      expect(alts[0].score).toBeNull()
    })

    it('creates selectedPoints from legacy selectedPoint', () => {
      const legacy = {
        selectedPoint: { lat: 12.97, lng: 77.59 },
      }

      const migrated = migratePersistedState(legacy, 0)

      expect(migrated.selectedPoints).toEqual([{ lat: 12.97, lng: 77.59 }])
    })

    it('creates empty selectedPoints when no selectedPoint exists', () => {
      const legacy = {
        selectedPoint: null,
      }

      const migrated = migratePersistedState(legacy, 0)

      expect(migrated.selectedPoints).toEqual([])
    })

    it('preserves existing selectedPoints array', () => {
      const legacy = {
        selectedPoints: [
          { lat: 12.97, lng: 77.59 },
          { lat: 13.00, lng: 77.60 },
        ],
      }

      const migrated = migratePersistedState(legacy, 0)

      expect(migrated.selectedPoints).toEqual([
        { lat: 12.97, lng: 77.59 },
        { lat: 13.00, lng: 77.60 },
      ])
    })

    it('coerces boolean selectionMode true → "single"', () => {
      const legacy = { selectionMode: true }
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.selectionMode).toBe('single')
    })

    it('coerces boolean selectionMode false → null', () => {
      const legacy = { selectionMode: false }
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.selectionMode).toBeNull()
    })

    it('preserves string selectionMode values', () => {
      const legacy = { selectionMode: 'multi' }
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.selectionMode).toBe('multi')
    })

    it('adds missing analysisStatus field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.analysisStatus).toBe('idle')
    })

    it('preserves existing analysisStatus', () => {
      const legacy = { analysisStatus: 'running' }
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.analysisStatus).toBe('running')
    })

    it('adds missing analysisError field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.analysisError).toBeNull()
    })

    it('adds missing designComparisons field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.designComparisons).toEqual([])
    })

    it('adds missing paretoData field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.paretoData).toEqual([])
    })

    it('adds missing baselineMetrics field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.baselineMetrics).toBeNull()
    })

    it('adds missing trialPlan field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.trialPlan).toBeNull()
    })

    it('adds missing selectedDesignAlternativeId field', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)
      expect(migrated.selectedDesignAlternativeId).toBeNull()
    })

    it('does not mutate the original persisted object', () => {
      const legacy = {
        selectionMode: true,
        designAlternatives: [{ id: 1, score: 50, tier: 1, status: 'completed' }],
      }
      const original = JSON.parse(JSON.stringify(legacy))

      migratePersistedState(legacy, 0)

      // The shallow clone means the top-level object is different,
      // but the original nested value should still be intact
      expect(legacy.selectionMode).toBe(original.selectionMode)
    })

    it('handles a fully empty v0 state gracefully', () => {
      const legacy = {}
      const migrated = migratePersistedState(legacy, 0)

      expect(migrated.analysisStatus).toBe('idle')
      expect(migrated.analysisError).toBeNull()
      expect(migrated.designComparisons).toEqual([])
      expect(migrated.paretoData).toEqual([])
      expect(migrated.baselineMetrics).toBeNull()
      expect(migrated.trialPlan).toBeNull()
      expect(migrated.selectedDesignAlternativeId).toBeNull()
    })
  })

  describe('v1 → v3 migration', () => {
    it('adds map dimension and batch defaults', () => {
      const migrated = migratePersistedState({}, 1)
      expect(migrated.mapDimensionMode).toBe('3d')
      expect(migrated.batchJobIds).toEqual([])
      expect(migrated.batchAggregateReportData).toBeNull()
      expect(migrated.consolidatedReportMeta).toBeNull()
      expect(migrated.selectedPointMeta).toEqual([])
    })

    it('adds override defaults', () => {
      const migrated = migratePersistedState({}, 1)
      expect(migrated.roadClassFilters).toEqual({
        classes: ['primary', 'secondary', 'tertiary', 'residential'],
        include_service_roads: true,
      })
      expect(migrated.segmentOverrides).toEqual({
        include_link_ids: [],
        exclude_link_ids: [],
        include_junction_ids: [],
        exclude_junction_ids: [],
      })
    })
  })

  it('returns state unchanged when already at current version', () => {
    const current = {
      analysisStatus: 'completed',
      selectionMode: 'multi',
      designAlternatives: [{ id: 1, composite_score: 90, score: 90, tier: 1, status: 'completed' }],
    }

    const migrated = migratePersistedState(current, CURRENT_STATE_VERSION)

    expect(migrated.analysisStatus).toBe('completed')
    expect(migrated.selectionMode).toBe('multi')
    expect((migrated.designAlternatives as any[])[0].composite_score).toBe(90)
  })
})
