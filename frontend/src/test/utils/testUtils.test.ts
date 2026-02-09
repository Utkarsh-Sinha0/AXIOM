import { describe, it, expect } from 'vitest'

// Simple utility functions for testing
export const formatJobId = (id: string): string => {
  return id.startsWith('job-') ? id : `job-${id}`
}

export const validateGeoJSON = (geojson: any): boolean => {
  if (!geojson || typeof geojson !== 'object') return false
  if (geojson.type !== 'FeatureCollection') return false
  if (!Array.isArray(geojson.features)) return false
  return true
}

export const calculateDistance = (coord1: number[], coord2: number[]): number => {
  const [lon1, lat1] = coord1
  const [lon2, lat2] = coord2
  const R = 6371 // Earth's radius in km
  const dLat = (lat2 - lat1) * Math.PI / 180
  const dLon = (lon2 - lon1) * Math.PI / 180
  const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
    Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
    Math.sin(dLon/2) * Math.sin(dLon/2)
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a))
  return R * c
}

describe('Utility Functions', () => {
  describe('formatJobId', () => {
    it('formats job ID with job- prefix', () => {
      expect(formatJobId('123')).toBe('job-123')
      expect(formatJobId('abc')).toBe('job-abc')
    })

    it('keeps existing job- prefix', () => {
      expect(formatJobId('job-123')).toBe('job-123')
      expect(formatJobId('job-abc')).toBe('job-abc')
    })

    it('handles empty string', () => {
      expect(formatJobId('')).toBe('job-')
    })

    it('handles special characters', () => {
      expect(formatJobId('job-123@#$')).toBe('job-123@#$')
    })
  })

  describe('validateGeoJSON', () => {
    it('validates correct GeoJSON FeatureCollection', () => {
      const validGeoJSON = {
        type: 'FeatureCollection',
        features: []
      }
      expect(validateGeoJSON(validGeoJSON)).toBe(true)
    })

    it('validates GeoJSON with features', () => {
      const validGeoJSON = {
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: {},
            geometry: {
              type: 'Point',
              coordinates: [0, 0]
            }
          }
        ]
      }
      expect(validateGeoJSON(validGeoJSON)).toBe(true)
    })

    it('rejects null/undefined', () => {
      expect(validateGeoJSON(null)).toBe(false)
      expect(validateGeoJSON(undefined)).toBe(false)
    })

    it('rejects non-objects', () => {
      expect(validateGeoJSON('string')).toBe(false)
      expect(validateGeoJSON(123)).toBe(false)
      expect(validateGeoJSON([])).toBe(false)
    })

    it('rejects wrong type', () => {
      const wrongType = {
        type: 'Feature',
        features: []
      }
      expect(validateGeoJSON(wrongType)).toBe(false)
    })

    it('rejects missing features', () => {
      const noFeatures = {
        type: 'FeatureCollection'
      }
      expect(validateGeoJSON(noFeatures)).toBe(false)
    })

    it('rejects non-array features', () => {
      const invalidFeatures = {
        type: 'FeatureCollection',
        features: 'not an array'
      }
      expect(validateGeoJSON(invalidFeatures)).toBe(false)
    })
  })

  describe('calculateDistance', () => {
    it('calculates distance between two points', () => {
      const bangalore = [77.5946, 12.9716]
      const mumbai = [72.8777, 19.0760]
      const distance = calculateDistance(bangalore, mumbai)
      
      expect(distance).toBeGreaterThan(800)
      expect(distance).toBeLessThan(1000)
    })

    it('returns 0 for same coordinates', () => {
      const coords = [77.5946, 12.9716]
      expect(calculateDistance(coords, coords)).toBe(0)
    })

    it('handles negative coordinates', () => {
      const point1 = [-74.0060, 40.7128] // New York
      const point2 = [-0.1278, 51.5074] // London
      const distance = calculateDistance(point1, point2)
      
      expect(distance).toBeGreaterThan(5000)
      expect(distance).toBeLessThan(6000)
    })

    it('handles coordinates at equator', () => {
      const point1 = [0, 0]
      const point2 = [1, 0]
      const distance = calculateDistance(point1, point2)
      
      expect(distance).toBeGreaterThan(100)
      expect(distance).toBeLessThan(120)
    })

    it('handles coordinates at poles', () => {
      const point1 = [0, 90] // North Pole
      const point2 = [0, -90] // South Pole
      const distance = calculateDistance(point1, point2)
      
      expect(distance).toBeCloseTo(20015, 0) // Half Earth circumference
    })
  })
})
