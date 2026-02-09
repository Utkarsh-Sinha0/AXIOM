import React from 'react';
import { Search } from 'lucide-react';
import { useCorridorStore } from '../../stores/useCorridorStore';

interface MapSearchBarProps {
  compact?: boolean;
  className?: string;
}

export const MapSearchBar: React.FC<MapSearchBarProps> = ({ compact = false, className = '' }) => {
  const { setMapSearchTarget, setSelectionMode, setSelectedPoint } = useCorridorStore();
  const [query, setQuery] = React.useState('');
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [token, setToken] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    const loadToken = async () => {
      try {
        const response = await fetch('/api/v1/config/mapbox-token');
        if (!response.ok) {
          throw new Error(`Token request failed (${response.status})`);
        }
        const data = await response.json();
        if (!cancelled) {
          setToken(data?.available ? data.token : null);
        }
      } catch (_) {
        if (!cancelled) {
          setToken(null);
        }
      }
    };
    void loadToken();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSearch = async () => {
    const trimmed = query.trim();
    if (!trimmed) {
      setError('Enter a location to search.');
      return;
    }
    if (!token) {
      setError('Map search unavailable (missing Mapbox token).');
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const url = `https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(trimmed)}.json?access_token=${token}&limit=1`;
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`Search failed (${response.status})`);
      }
      const data = await response.json();
      const feature = data?.features?.[0];
      if (!feature || !Array.isArray(feature.center)) {
        setError('No results found.');
        return;
      }
      const [lng, lat] = feature.center;
      setSelectedPoint(null);
      setSelectionMode('single');
      setMapSearchTarget({ lat, lng, zoom: 14 });
    } catch (err: any) {
      setError(err?.message || 'Search failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`flex flex-col gap-1 items-center ${className}`}>
      <div className={`surface-panel ${compact ? 'px-4 py-2 w-[320px] md:w-[420px] lg:w-[520px]' : 'px-5 py-2.5 w-[520px] sm:w-[640px] md:w-[720px] lg:w-[760px]'} flex items-center gap-3 max-w-[90vw]`}>
        <Search size={14} className="text-slate-600" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              void handleSearch();
            }
          }}
          placeholder="Search location"
          className="bg-transparent text-xs text-slate-800 placeholder:text-slate-500 outline-none flex-1"
        />
        <button
          type="button"
          onClick={() => void handleSearch()}
          className="text-[11px] font-semibold text-primary"
          disabled={loading}
        >
          {loading ? '...' : 'Go'}
        </button>
      </div>
      {error && <div className="text-[11px] text-secondary">{error}</div>}
    </div>
  );
};
