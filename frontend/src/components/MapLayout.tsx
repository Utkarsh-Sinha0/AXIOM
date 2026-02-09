import React, { useMemo, useCallback, useRef } from 'react';
import MapboxMap, { NavigationControl as MapboxNavigationControl, Source as MapboxSource, Layer as MapboxLayer, Marker as MapboxMarker, Popup as MapboxPopup } from 'react-map-gl/mapbox';
import MaplibreMap, { NavigationControl as MaplibreNavigationControl, Source as MaplibreSource, Layer as MaplibreLayer, Marker as MaplibreMarker, Popup as MaplibrePopup } from 'react-map-gl/maplibre';
import 'mapbox-gl/dist/mapbox-gl.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import { useCorridorStore } from '../stores/useCorridorStore';
import { MapPin } from 'lucide-react';

const MAPBOX_LIGHT_STYLE = 'mapbox://styles/mapbox/light-v11';
const MAPBOX_SAT_STYLE = 'mapbox://styles/mapbox/satellite-streets-v12';
const MAPLIBRE_FALLBACK_STYLE = 'https://demotiles.maplibre.org/style.json';

const createGeoJSONCircle = (center: { lat: number; lng: number }, radiusInMeters: number, points = 64) => {
    const coords = {
        latitude: center.lat,
        longitude: center.lng,
    };

    const km = radiusInMeters / 1000;
    const ret = [] as number[][];
    const distanceX = km / (111.32 * Math.cos(coords.latitude * Math.PI / 180));
    const distanceY = km / 110.574;

    let theta, x, y;
    for (let i = 0; i < points; i++) {
        theta = (i / points) * (2 * Math.PI);
        x = distanceX * Math.cos(theta);
        y = distanceY * Math.sin(theta);

        ret.push([coords.longitude + x, coords.latitude + y]);
    }
    ret.push(ret[0]);

    return {
        type: 'Feature' as const,
        properties: {},
        geometry: {
            type: 'Polygon' as const,
            coordinates: [ret],
        },
    };
};

export const MapLayout: React.FC = () => {
    const {
        corridorGeoJSON,
        fetchCorridorData,
        activeJobId,
        selectionMode,
        selectedPoint,
        selectedPoints,
        selectedPointMeta,
        setSelectedPoint,
        setSelectedPoints,
        setSelectedPointMeta,
        setSelectionMode,
        setAnalysisError,
        analysisRadius,
        reportData,
        beforeAfterMode,
        mapStyleMode,
        mapDimensionMode,
        mapProvider,
        setMapProvider,
        mapSearchTarget,
        setMapSearchTarget,
    } = useCorridorStore();

    const mapRef = useRef<any>(null);
    const mountedRef = useRef(true);
    const initialViewState = React.useMemo(() => ({
        longitude: 77.5946,
        latitude: 12.9716,
        zoom: 12.5,
        pitch: mapDimensionMode === '3d' ? 55 : 0,
        bearing: mapDimensionMode === '3d' ? -20 : 0,
    }), [mapDimensionMode]);

    React.useEffect(() => {
        if (activeJobId && !corridorGeoJSON) {
            void Promise.resolve(fetchCorridorData(activeJobId)).catch((error) => {
                console.error('Fetch error:', error);
            });
        }
    }, [activeJobId, corridorGeoJSON, fetchCorridorData]);

    React.useEffect(() => {
        return () => {
            mountedRef.current = false;
        };
    }, []);

    React.useEffect(() => {
        if (!mapSearchTarget) return;
        const { lat, lng, zoom } = mapSearchTarget;
        const mapInstance = mapRef.current;
        if (mapInstance?.flyTo) {
            mapInstance.flyTo({ center: [lng, lat], zoom: zoom ?? 14, duration: 1200, essential: true });
        } else if (mapInstance?.getMap?.()) {
            mapInstance.getMap().flyTo({ center: [lng, lat], zoom: zoom ?? 14, duration: 1200, essential: true });
        }
        setMapSearchTarget(null);
    }, [mapSearchTarget, setMapSearchTarget]);

    const [mapboxToken, setMapboxToken] = React.useState<string | null>(null);
    const [tokenStatus, setTokenStatus] = React.useState<'loading' | 'ready' | 'error'>('loading');
    const [tokenReloadKey, setTokenReloadKey] = React.useState(0);
    const [mapLoadError, setMapLoadError] = React.useState<{ provider: 'mapbox' | 'maplibre'; message: string; raw?: any } | null>(null);

    const handleMapLoad = useCallback(() => {
        setMapLoadError(null);
    }, []);

    const handleMapError = useCallback((event: any, provider: 'mapbox' | 'maplibre') => {
        const message = String(
            event?.error?.message
            || event?.error?.toString?.()
            || event?.message
            || 'Map failed to load.'
        );
        setMapLoadError({ provider, message, raw: event });
    }, []);

    React.useEffect(() => {
        if (mapProvider !== 'mapbox') {
            return;
        }
        let cancelled = false;

        const loadToken = async () => {
            const maxAttempts = 8;
            for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
                try {
                    const response = await fetch('/api/v1/config/mapbox-token');
                    if (!response.ok) {
                        throw new Error(`Token request failed with ${response.status}`);
                    }
                    const data = await response.json();
                    if (!cancelled) {
                        const token = data?.available ? data.token : null;
                        setMapboxToken(token);
                        setTokenStatus(token ? 'ready' : 'error');
                    }
                    return;
                } catch (error) {
                    const isLastAttempt = attempt === maxAttempts;
                    if (isLastAttempt) {
                        if (!cancelled) {
                            setMapboxToken(null);
                            setTokenStatus('error');
                        }
                        console.warn('Mapbox token unavailable:', error);
                        return;
                    }
                    await new Promise((resolve) => setTimeout(resolve, Math.min(1000 * attempt, 5000)));
                }
            }
        };

        setTokenStatus('loading');
        void loadToken();

        return () => {
            cancelled = true;
        };
    }, [tokenReloadKey, mapProvider]);

    const handleMapClick = useCallback((event: any) => {
        if (!selectionMode) return;

        const { lng, lat } = event.lngLat;
        const clickedPoint = { lat, lng };

        if (selectionMode === 'single') {
            const id = typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : `${Date.now()}`;
            setSelectedPoint(clickedPoint);
            setSelectedPoints([clickedPoint]);
            setSelectedPointMeta([
                {
                    id,
                    label: 'J1',
                    lat,
                    lng,
                    source: 'map',
                    addedAt: new Date().toISOString(),
                    geometry_mode: 'osm_radius',
                },
            ]);
            setSelectionMode(null);
            setAnalysisError(null);
            return;
        }

        const duplicate = selectedPoints.some((point) => {
            const latDiff = Math.abs(point.lat - lat);
            const lngDiff = Math.abs(point.lng - lng);
            return latDiff < 0.00025 && lngDiff < 0.00025;
        });

        if (duplicate) {
            setAnalysisError('Point already selected. Click a different junction.');
            return;
        }

        if (selectedPoints.length >= 5) {
            setAnalysisError('Maximum 5 locations can be selected in multi-point mode.');
            return;
        }

        const nextPoints = [...selectedPoints, clickedPoint];
        const nextMeta = nextPoints.map((point, index) => {
            const existing = selectedPointMeta[index];
            return {
                id: existing?.id || (typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : `${Date.now()}-${index}`),
                label: `J${index + 1}`,
                lat: point.lat,
                lng: point.lng,
                source: 'map' as const,
                addedAt: existing?.addedAt || new Date().toISOString(),
                geometry_geojson: existing?.geometry_geojson,
                geometry_mode: existing?.geometry_mode || 'osm_radius',
            };
        });
        setSelectedPoints(nextPoints);
        setSelectedPoint(clickedPoint);
        setSelectedPointMeta(nextMeta);
        setAnalysisError(null);
    }, [
        selectionMode,
        selectedPoints,
        selectedPointMeta,
        setSelectedPoint,
        setSelectedPoints,
        setSelectedPointMeta,
        setSelectionMode,
        setAnalysisError,
    ]);

    const radiusGeoJSON = useMemo(() => {
        const scopePoints = selectedPoints.length > 0 ? selectedPoints : (selectedPoint ? [selectedPoint] : []);
        if (scopePoints.length === 0) return null;
        return {
            type: 'FeatureCollection' as const,
            features: scopePoints.map((point) => createGeoJSONCircle(point, analysisRadius)),
        };
    }, [selectedPoint, selectedPoints, analysisRadius]);

    const riskGeoJSON = useMemo(() => {
        const points = reportData?.accident_risk_points;
        if (!points || !Array.isArray(points)) return null;

        return {
            type: 'FeatureCollection' as const,
            features: points.map((point: any, index: number) => ({
                type: 'Feature' as const,
                properties: {
                    id: point.id,
                    index: index + 1,
                    classification: point.classification,
                    severity: beforeAfterMode === 'before'
                        ? (point.before_severity || point.severity || 'medium')
                        : (point.after_severity || point.severity || 'medium'),
                    before_severity: point.before_severity || point.severity || 'medium',
                    after_severity: point.after_severity || point.severity || 'medium',
                    risk: beforeAfterMode === 'before' ? point.before_risk : point.after_risk,
                    before_risk: point.before_risk,
                    after_risk: point.after_risk,
                    reduction_pct: point.reduction_pct,
                    evidence: Array.isArray(point.evidence) ? point.evidence.join('; ') : '',
                },
                geometry: {
                    type: 'Point' as const,
                    coordinates: [point.lon, point.lat],
                },
            })),
        };
    }, [reportData, beforeAfterMode]);

    const [hoveredRisk, setHoveredRisk] = React.useState<{
        id: string;
        index: number;
        lon: number;
        lat: number;
        classification: string;
        severity: string;
        beforeSeverity: string;
        afterSeverity: string;
        before: number;
        after: number;
        reduction: number;
        evidence: string;
    } | null>(null);

    const handleMapHover = useCallback((event: any) => {
        const features = event.features || [];
        const riskFeature = features.find((f: any) => f.layer && (f.layer.id === 'risk-points' || f.layer.id === 'risk-point-labels'));
        if (!riskFeature) {
            setHoveredRisk(null);
            return;
        }
        const coords = riskFeature.geometry?.coordinates || [];
        const props = riskFeature.properties || {};
        setHoveredRisk({
            id: props.id,
            index: Number(props.index || 0),
            lon: Number(coords[0]),
            lat: Number(coords[1]),
            classification: props.classification || 'unknown',
            severity: props.severity || 'unknown',
            beforeSeverity: props.before_severity || 'unknown',
            afterSeverity: props.after_severity || 'unknown',
            before: Number(props.before_risk || 0),
            after: Number(props.after_risk || 0),
            reduction: Number(props.reduction_pct || 0),
            evidence: props.evidence || '',
        });
    }, []);

    // Only register interactive layer IDs when the layers actually exist.
    // Mapbox GL can throw if asked to query a non-existent layer, which can break pointer interactions.
    const interactiveLayerIds = useMemo(() => {
        if (!riskGeoJSON) return undefined;
        return ['risk-points', 'risk-point-labels'];
    }, [riskGeoJSON]);

    const buildingLayer = useMemo(() => (
        <MapboxLayer
            id="3d-buildings"
            source="composite"
            source-layer="building"
            filter={['==', 'extrude', 'true']}
            type="fill-extrusion"
            minzoom={14.5}
            paint={{
                'fill-extrusion-color': '#b9c4d1',
                'fill-extrusion-height': [
                    'interpolate',
                    ['linear'],
                    ['zoom'],
                    15,
                    0,
                    15.05,
                    ['get', 'height'],
                ],
                'fill-extrusion-base': [
                    'interpolate',
                    ['linear'],
                    ['zoom'],
                    15,
                    0,
                    15.05,
                    ['get', 'min_height'],
                ],
                'fill-extrusion-opacity': 0.7,
            }}
        />
    ), []);

    React.useEffect(() => {
        const mapInstance = mapRef.current?.getMap?.() || mapRef.current;
        if (!mapInstance?.easeTo) return;

        if (mapDimensionMode === '2d') {
            mapInstance.easeTo({
                pitch: 0,
                bearing: 0,
                duration: 650,
                essential: true,
            });
        } else {
            mapInstance.easeTo({
                pitch: 55,
                bearing: -20,
                duration: 650,
                essential: true,
            });
        }
    }, [mapDimensionMode]);

    const isMaplibre = mapProvider === 'maplibre';
    const mapStyle = isMaplibre
        ? MAPLIBRE_FALLBACK_STYLE
        : (mapStyleMode === 'light' ? MAPBOX_LIGHT_STYLE : MAPBOX_SAT_STYLE);

    // Select the correct react-map-gl implementation based on provider choice.
    const Map = isMaplibre ? MaplibreMap : MapboxMap;
    const NavigationControl = isMaplibre ? MaplibreNavigationControl : MapboxNavigationControl;
    const Source = isMaplibre ? MaplibreSource : MapboxSource;
    const Layer = isMaplibre ? MaplibreLayer : MapboxLayer;
    const Marker = isMaplibre ? MaplibreMarker : MapboxMarker;
    const Popup = isMaplibre ? MaplibrePopup : MapboxPopup;

    if (!isMaplibre && (tokenStatus !== 'ready' || !mapboxToken)) {
        return (
            <div className="absolute inset-0 w-full h-full">
                <div className="absolute inset-0 warp-field" />
                <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_30%,rgba(66,133,244,0.18),transparent_60%)]" />
                <div className="absolute inset-0 flex items-center justify-center">
                    <div className="surface-panel px-6 py-4 text-center text-sm text-slate-600">
                        {tokenStatus === 'loading'
                            ? 'Loading map layers...'
                            : 'Mapbox token unavailable. Check MAPBOX_PUBLIC_TOKEN.'}
                        {tokenStatus === 'error' && (
                            <div className="mt-3 flex items-center justify-center gap-2">
                                <button
                                    onClick={() => setTokenReloadKey((prev) => prev + 1)}
                                    className="glass-button px-4 py-2 rounded-xl text-xs font-semibold"
                                >
                                    Retry map load
                                </button>
                                <button
                                    onClick={() => setMapProvider('maplibre')}
                                    className="glass-button px-4 py-2 rounded-xl text-xs font-semibold"
                                >
                                    Use fallback map
                                </button>
                            </div>
                        )}
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="absolute inset-0 w-full h-full">
            <Map
                ref={mapRef}
                initialViewState={initialViewState}
                style={{ width: '100%', height: '100%' }}
                mapStyle={mapStyle}
                {...(!isMaplibre ? { mapboxAccessToken: mapboxToken ?? undefined } : {})}
                attributionControl={false}
                cursor={selectionMode ? 'crosshair' : 'grab'}
                onClick={handleMapClick}
                interactiveLayerIds={interactiveLayerIds}
                onMouseMove={riskGeoJSON ? handleMapHover : undefined}
                onMouseLeave={() => setHoveredRisk(null)}
                onLoad={handleMapLoad}
                onError={(e: any) => handleMapError(e, isMaplibre ? 'maplibre' : 'mapbox')}
            >
                <NavigationControl position="bottom-right" />

                {!isMaplibre && mapboxToken && mapDimensionMode === '3d' && buildingLayer}

                {/* Mapbox Traffic Layer - real-time traffic visualization */}
                {!isMaplibre && mapboxToken && (
                    <MapboxSource
                        id="mapbox-traffic"
                        type="vector"
                        url="mapbox://mapbox.mapbox-traffic-v1"
                    >
                        <MapboxLayer
                            id="traffic-flow"
                            type="line"
                            source-layer="traffic"
                            minzoom={11}
                            paint={{
                                'line-width': 2,
                                'line-color': [
                                    'match',
                                    ['get', 'congestion'],
                                    'low', '#34A853',
                                    'moderate', '#FBBC04',
                                    'heavy', '#EA4335',
                                    'severe', '#C5221F',
                                    '#9AA0A6',
                                ],
                                'line-opacity': 0.55,
                            }}
                        />
                    </MapboxSource>
                )}

                {/* Isochrone polygons from enrichment data */}
                {reportData?.mapbox_enrichment?.isochrones && (
                    <Source
                        id="isochrones"
                        type="geojson"
                        data={{
                            type: 'FeatureCollection' as const,
                            features: reportData.mapbox_enrichment.isochrones.map((iso: any, idx: number) => ({
                                type: 'Feature',
                                properties: { minutes: iso.minutes, index: idx },
                                geometry: iso.geometry,
                            })),
                        }}
                    >
                        <Layer
                            id="isochrone-fill"
                            type="fill"
                            paint={{
                                'fill-color': [
                                    'match',
                                    ['get', 'minutes'],
                                    5, '#34A853',
                                    10, '#FBBC04',
                                    15, '#EA4335',
                                    '#9AA0A6',
                                ],
                                'fill-opacity': 0.08,
                            }}
                        />
                        <Layer
                            id="isochrone-border"
                            type="line"
                            paint={{
                                'line-color': [
                                    'match',
                                    ['get', 'minutes'],
                                    5, '#34A853',
                                    10, '#FBBC04',
                                    15, '#EA4335',
                                    '#9AA0A6',
                                ],
                                'line-width': 1.5,
                                'line-dasharray': [4, 2],
                                'line-opacity': 0.5,
                            }}
                        />
                    </Source>
                )}

                {mapLoadError && mapLoadError.provider === (isMaplibre ? 'maplibre' : 'mapbox') && (
                    <div className="absolute top-4 left-4 z-20 max-w-[320px] surface-panel px-4 py-3 text-xs text-slate-700 space-y-2">
                        <div className="font-semibold">Map failed to load</div>
                        <div className="text-[11px] text-slate-600 break-words">{mapLoadError.message}</div>
                        <div className="flex gap-2">
                            {!isMaplibre ? (
                                <button
                                    type="button"
                                    className="glass-button px-3 py-1.5 rounded-lg text-[11px] font-semibold"
                                    onClick={() => setMapProvider('maplibre')}
                                >
                                    Switch to fallback
                                </button>
                            ) : (
                                <button
                                    type="button"
                                    className="glass-button px-3 py-1.5 rounded-lg text-[11px] font-semibold"
                                    onClick={() => setMapProvider('mapbox')}
                                >
                                    Try Mapbox again
                                </button>
                            )}
                            <button
                                type="button"
                                className="glass-button px-3 py-1.5 rounded-lg text-[11px] font-semibold"
                                onClick={() => setMapLoadError(null)}
                            >
                                Dismiss
                            </button>
                        </div>
                    </div>
                )}

                {radiusGeoJSON && (
                    <Source id="selection-radius" type="geojson" data={radiusGeoJSON}>
                        <Layer
                            id="radius-fill"
                            type="fill"
                            paint={{
                                'fill-color': '#4285F4',
                                'fill-opacity': 0.12,
                            }}
                        />
                        <Layer
                            id="radius-border"
                            type="line"
                            paint={{
                                'line-color': '#4285F4',
                                'line-width': 2,
                                'line-dasharray': [2, 2],
                                'line-opacity': 0.6,
                            }}
                        />
                    </Source>
                )}

                {(selectedPoints.length > 0 ? selectedPoints : (selectedPoint ? [selectedPoint] : [])).map((point, index) => (
                    <Marker key={`${point.lat}-${point.lng}-${index}`} longitude={point.lng} latitude={point.lat} anchor="bottom">
                        <div className="relative flex flex-col items-center">
                            <MapPin className="text-primary fill-primary/15" size={30} />
                            <div className="mt-[-6px] rounded-full bg-white/95 border border-primary/40 px-1.5 py-0.5 text-[10px] font-bold text-primary">
                                J{index + 1}
                            </div>
                        </div>
                    </Marker>
                ))}

                {corridorGeoJSON && (
                    <Source id="corridor-data" type="geojson" data={corridorGeoJSON}>
                        <Layer
                            id="road-links"
                            type="line"
                            paint={{
                                'line-color': beforeAfterMode === 'after' ? '#34A853' : '#4285F4',
                                'line-width': 2,
                                'line-opacity': 0.7,
                            }}
                            filter={['==', 'type', 'link']}
                        />
                        <Layer
                            id="road-links-highlight"
                            type="line"
                            paint={{
                                'line-color': beforeAfterMode === 'after' ? '#81C995' : '#8AB4F8',
                                'line-width': 4,
                                'line-opacity': 0.65,
                                'line-blur': 1,
                            }}
                            filter={['all', ['==', 'type', 'link'], ['>', 'capacity', 2000]]}
                        />
                        <Layer
                            id="junctions"
                            type="circle"
                            paint={{
                                'circle-radius': 4,
                                'circle-color': '#FBBC04',
                                'circle-stroke-width': 1,
                                'circle-stroke-color': '#1f2937',
                                'circle-opacity': 0.9,
                            }}
                            filter={['==', 'type', 'junction']}
                        />
                    </Source>
                )}

                {riskGeoJSON && (
                    <Source id="risk-points" type="geojson" data={riskGeoJSON}>
                        <Layer
                            id="risk-heatmap"
                            type="heatmap"
                            paint={{
                                'heatmap-weight': ['get', 'risk'],
                                'heatmap-intensity': 1.1,
                                'heatmap-radius': 24,
                                'heatmap-opacity': 0.6,
                                'heatmap-color': [
                                    'interpolate',
                                    ['linear'],
                                    ['heatmap-density'],
                                    0,
                                    'rgba(66,133,244,0)',
                                    0.3,
                                    'rgba(66,133,244,0.4)',
                                    0.6,
                                    'rgba(251,188,4,0.55)',
                                    0.9,
                                    'rgba(234,67,53,0.75)',
                                ],
                            }}
                        />
                        <Layer
                            id="risk-points"
                            type="circle"
                            paint={{
                                'circle-radius': 6,
                                'circle-color': [
                                    'match',
                                    ['get', 'severity'],
                                    'high', '#EA4335',
                                    'medium', '#FBBC04',
                                    'low', '#34A853',
                                    '#EA4335',
                                ],
                                'circle-opacity': 0.85,
                                'circle-stroke-color': '#0f172a',
                                'circle-stroke-width': 1,
                            }}
                        />
                        <Layer
                            id="risk-point-labels"
                            type="symbol"
                            layout={{
                                'text-field': ['to-string', ['get', 'index']],
                                'text-size': 10,
                                'text-offset': [0, -1.2],
                                'text-allow-overlap': true,
                            }}
                            paint={{
                                'text-color': '#0f172a',
                                'text-halo-color': '#ffffff',
                                'text-halo-width': 1,
                            }}
                        />
                    </Source>
                )}

                {hoveredRisk && (
                    <Popup
                        longitude={hoveredRisk.lon}
                        latitude={hoveredRisk.lat}
                        closeButton={false}
                        closeOnClick={false}
                        anchor="bottom"
                        offset={20}
                    >
                        <div className="glass-panel p-3 text-xs text-slate-700 min-w-[200px]">
                            <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">
                                Risk Point R{hoveredRisk.index}
                            </div>
                            <div className="text-sm font-semibold mt-1">{hoveredRisk.classification}</div>
                            <div className="text-[11px] text-slate-500 mt-1">Severity: {hoveredRisk.severity}</div>
                            <div className="text-[11px] text-slate-500">Before Severity: {hoveredRisk.beforeSeverity}</div>
                            <div className="text-[11px] text-slate-500">After Severity: {hoveredRisk.afterSeverity}</div>
                            <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-slate-600">
                                <div>Before: {hoveredRisk.before}</div>
                                <div>After: {hoveredRisk.after}</div>
                                <div>Reduction: {hoveredRisk.reduction}%</div>
                                <div>Mode: {beforeAfterMode}</div>
                            </div>
                            {hoveredRisk.evidence && (
                                <div className="text-[11px] text-slate-500 mt-2">{hoveredRisk.evidence}</div>
                            )}
                        </div>
                    </Popup>
                )}
            </Map>

            {(riskGeoJSON || reportData?.mapbox_enrichment?.isochrones) && (
                <div className="absolute bottom-6 left-6 pointer-events-auto">
                    <div className="glass-panel px-3 py-2 text-[11px] text-slate-600 space-y-1">
                        {riskGeoJSON && (
                            <>
                                <div className="text-[10px] uppercase tracking-[0.3em] text-slate-400 font-mono">Risk Legend</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-full bg-[#EA4335]" /> High risk</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-full bg-[#FBBC04]" /> Medium risk</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-full bg-[#34A853]" /> Low risk</div>
                                <div className="text-[10px] text-slate-500">Hover points for before/after reduction.</div>
                            </>
                        )}
                        {!isMaplibre && (
                            <>
                                <div className="text-[10px] uppercase tracking-[0.3em] text-slate-400 font-mono mt-2">Traffic Flow</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-3 h-0.5 bg-[#34A853]" /> Low congestion</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-3 h-0.5 bg-[#FBBC04]" /> Moderate</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-3 h-0.5 bg-[#EA4335]" /> Heavy</div>
                            </>
                        )}
                        {reportData?.mapbox_enrichment?.isochrones && (
                            <>
                                <div className="text-[10px] uppercase tracking-[0.3em] text-slate-400 font-mono mt-2">Drive Time</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-sm bg-[#34A853]/20 border border-[#34A853]" /> 5 min</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-sm bg-[#FBBC04]/20 border border-[#FBBC04]" /> 10 min</div>
                                <div className="flex items-center gap-2"><span className="inline-block w-2 h-2 rounded-sm bg-[#EA4335]/20 border border-[#EA4335]" /> 15 min</div>
                            </>
                        )}
                    </div>
                </div>
            )}

            <div className="absolute inset-0 pointer-events-none bg-[radial-gradient(circle_at_50%_30%,rgba(148,163,184,0.18),transparent_60%)]" />
            <div className="absolute inset-0 pointer-events-none bg-[linear-gradient(120deg,rgba(148,163,184,0.08),rgba(203,213,225,0.08),rgba(226,232,240,0.06))] mix-blend-multiply" />
        </div>
    );
};
