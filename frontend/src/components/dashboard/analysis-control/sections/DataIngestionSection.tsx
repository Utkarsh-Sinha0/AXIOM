import React from 'react';
import { Upload } from 'lucide-react';
import { HoverInfo } from '../../../shared/HoverInfo';
import { datasetModeInfo } from '../config';
import type { DocumentMeta } from '../config';

interface TimeRange {
  id: string;
  start: string;
  end: string;
}

type DatasetMode = 'synthetic' | 'observed' | 'external';
type HeavyPolicyMode = 'standard' | 'night_only' | 'peak_restricted';

interface DataIngestionSectionProps {
  selectedPoint: { lat: number; lng: number } | null;
  analysisRadius: number;
  datasetMode: DatasetMode;
  onDatasetModeChange: (mode: DatasetMode) => void;
  documents: DocumentMeta[];
  documentIds: string[];
  onToggleDocumentId: (documentId: string) => void;
  onUpload: (file: File) => void;
  peakTimings: string[];
  onToggleTiming: (time: string) => void;
  peakTimeRanges: TimeRange[];
  onAddTimeRange: () => void;
  onUpdateTimeRange: (id: string, field: 'start' | 'end', value: string) => void;
  onRemoveTimeRange: (id: string) => void;
  stateCode: string;
  onStateCodeChange: (value: string) => void;
  heavySplitEnabled: boolean;
  onHeavySplitEnabledChange: (value: boolean) => void;
  busShare: number;
  truckShare: number;
  onBusShareChange: (value: number) => void;
  heavyPolicyMode: HeavyPolicyMode;
  onHeavyPolicyModeChange: (value: HeavyPolicyMode) => void;
  truckDayFactor: number;
  onTruckDayFactorChange: (value: number) => void;
  futureGrowth: number;
  onFutureGrowthChange: (value: number) => void;
  userDescription: string;
  onUserDescriptionChange: (value: string) => void;
  notesDocumentIds: string[];
  onToggleNotesDocumentId: (documentId: string) => void;
  calibrationId: string | null;
  useCalibration: boolean;
  onCalibrationIdChange: (id: string | null) => void;
  onUseCalibrationChange: (enabled: boolean) => void;
}

export const DataIngestionSection: React.FC<DataIngestionSectionProps> = ({
  selectedPoint,
  analysisRadius,
  datasetMode,
  onDatasetModeChange,
  documents,
  documentIds,
  onToggleDocumentId,
  onUpload,
  peakTimings,
  onToggleTiming,
  peakTimeRanges,
  onAddTimeRange,
  onUpdateTimeRange,
  onRemoveTimeRange,
  stateCode,
  onStateCodeChange,
  heavySplitEnabled,
  onHeavySplitEnabledChange,
  busShare,
  truckShare,
  onBusShareChange,
  heavyPolicyMode,
  onHeavyPolicyModeChange,
  truckDayFactor,
  onTruckDayFactorChange,
  futureGrowth,
  onFutureGrowthChange,
  userDescription,
  onUserDescriptionChange,
  notesDocumentIds,
  onToggleNotesDocumentId,
  calibrationId,
  useCalibration,
  onCalibrationIdChange,
  onUseCalibrationChange,
}) => {
  const [calibrationStatus, setCalibrationStatus] = React.useState<string | null>(null);
  const [calibrationObservedFlow, setCalibrationObservedFlow] = React.useState<number | null>(null);
  const [calibrationError, setCalibrationError] = React.useState<string | null>(null);
  const [calibrationBusy, setCalibrationBusy] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    let timer: number | null = null;

    const poll = async () => {
      if (!calibrationId) return;
      try {
        const response = await fetch(`/api/v1/calibration/${encodeURIComponent(calibrationId)}`, {
          headers: { Accept: 'application/json' },
        });
        if (!response.ok) {
          throw new Error(`Calibration status failed (${response.status})`);
        }
        const data = await response.json();
        if (cancelled) return;
        setCalibrationStatus(String(data?.status || 'pending'));
        setCalibrationObservedFlow(typeof data?.observed_flow_vph === 'number' ? data.observed_flow_vph : null);
        setCalibrationError(data?.error_message ? String(data.error_message) : null);

        const statusValue = String(data?.status || '');
        if (statusValue && !['completed', 'failed'].includes(statusValue)) {
          timer = window.setTimeout(poll, 2500);
        }
      } catch (err: unknown) {
        if (cancelled) return;
        setCalibrationError(err instanceof Error ? err.message : 'Calibration status check failed.');
      }
    };

    void poll();

    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [calibrationId]);

  const handleCalibrationUpload = async (file: File) => {
    setCalibrationBusy(true);
    setCalibrationError(null);
    try {
      if (!selectedPoint) {
        throw new Error('Select a location on the map before uploading calibration video.');
      }

      const form = new FormData();
      form.append('file', file);
      form.append('sample_seconds', '60');
      form.append('max_fps', '10');
      form.append('lat', String(selectedPoint.lat));
      form.append('lon', String(selectedPoint.lng));
      form.append('radius_m', String(analysisRadius));

      const response = await fetch('/api/v1/calibration/upload', {
        method: 'POST',
        body: form,
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `Calibration upload failed (${response.status})`);
      }

      const data = await response.json();
      const id = String(data?.calibration_id || '').trim();
      if (!id) {
        throw new Error('Calibration upload returned no calibration_id.');
      }
      onCalibrationIdChange(id);
      onUseCalibrationChange(true);
      setCalibrationStatus(String(data?.status || 'pending'));
    } catch (err: unknown) {
      setCalibrationError(err instanceof Error ? err.message : 'Calibration upload failed.');
    } finally {
      setCalibrationBusy(false);
    }
  };

  return (
    <>
      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">4. Data source *</label>
        <div className="grid grid-cols-3 gap-2">
          <HoverInfo
            title="Synthetic Baseline"
            status={datasetMode === 'synthetic' ? 'Current: Active' : 'Current: Inactive'}
            description={datasetModeInfo.synthetic.description}
            example={datasetModeInfo.synthetic.example}
            positionClassName="top-full left-0 mt-2"
          >
            <button
              onClick={() => onDatasetModeChange('synthetic')}
              className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border ${datasetMode === 'synthetic'
                ? 'border-primary bg-primary/10 text-primary'
                : 'border-white/35 bg-white/10 text-slate-600'
                }`}
            >
              Synthetic Baseline
            </button>
          </HoverInfo>
          <HoverInfo
            title="Upload Data"
            status={datasetMode === 'observed' ? 'Current: Active' : 'Current: Inactive'}
            description={datasetModeInfo.observed.description}
            example={datasetModeInfo.observed.example}
            positionClassName="top-full left-0 mt-2"
          >
            <button
              onClick={() => onDatasetModeChange('observed')}
              className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border ${datasetMode === 'observed'
                ? 'border-primary bg-primary/10 text-primary'
                : 'border-white/35 bg-white/10 text-slate-600'
                }`}
            >
              Upload Data
            </button>
          </HoverInfo>
          <HoverInfo
            title="External Snapshot"
            status={datasetMode === 'external' ? 'Current: Active' : 'Current: Inactive'}
            description={datasetModeInfo.external.description}
            example={datasetModeInfo.external.example}
            positionClassName="top-full left-0 mt-2"
          >
            <button
              onClick={() => onDatasetModeChange('external')}
              className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border ${datasetMode === 'external'
                ? 'border-primary bg-primary/10 text-primary'
                : 'border-white/35 bg-white/10 text-slate-600'
                }`}
            >
              External Snapshot
            </button>
          </HoverInfo>
        </div>
        <p className="text-[11px] text-slate-400">
          External mode pulls live weather + traffic speed snapshots. If sources are unavailable, a synthetic baseline is used and flagged in the report.
        </p>

        {datasetMode === 'observed' && (
          <div className="space-y-3">
            <HoverInfo
              title="Upload data (ZIP only)"
              status={documents.length > 0 ? `Current: ${documents.length} files` : 'Current: None uploaded'}
              description="Bundles all observed datasets into a single ZIP for strict schema validation and OCR."
              example="Include CSV counts + GTFS + PDFs in one ZIP to improve demand calibration."
              positionClassName="top-full left-0 mt-2"
            >
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-500 cursor-pointer">
                <Upload size={14} /> Upload traffic datasets
                <input
                  type="file"
                  accept=".zip"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) onUpload(file);
                  }}
                />
              </label>
            </HoverInfo>
            <div className="text-[11px] text-slate-400">
              Upload a single .zip with GeoJSON, OSM XML, Shapefile, CSV, GTFS, or PDF/image scans.
            </div>
            <div className="space-y-2 max-h-28 overflow-y-auto">
              {documents.length === 0 && (
                <div className="text-xs text-slate-400">No datasets uploaded yet.</div>
              )}
              {documents.map((doc) => (
                <label key={doc.id} className="flex items-center gap-2 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={documentIds.includes(doc.id)}
                    onChange={() => onToggleDocumentId(doc.id)}
                  />
                  <span className="truncate">{doc.filename}</span>
                </label>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">5. Peak timings *</label>
        <div className="grid grid-cols-3 gap-2">
          {['Morning Peak', 'Evening Peak', 'Festival'].map((timing) => (
            <HoverInfo
              key={timing}
              title={`Peak Timing: ${timing}`}
              status={peakTimings.includes(timing) ? 'Current: Enabled' : 'Current: Disabled'}
              description="Adjusts peak demand multipliers and SUMO load sizing for this window."
              example={timing === 'Festival'
                ? 'Use for holiday surges or match-day traffic.'
                : 'Use to reflect recurring commute peaks.'}
              positionClassName="top-full left-0 mt-2"
            >
              <button
                onClick={() => onToggleTiming(timing)}
                className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border ${peakTimings.includes(timing)
                  ? 'bg-primary text-white border-primary'
                  : 'border-white/35 bg-white/10 text-slate-600'
                  }`}
              >
                {timing}
              </button>
            </HoverInfo>
          ))}
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[11px] text-slate-400 uppercase tracking-[0.2em]">
            <span>Custom Time Ranges</span>
            <HoverInfo
              title="Custom time ranges"
              status={peakTimeRanges.length > 0 ? `Current: ${peakTimeRanges.length} ranges` : 'Current: None'}
              description="Adds exact HH:MM windows used to size peak-hour demand and SUMO duration."
              example="07:30-09:00, 17:30-20:00 for commute peaks."
              positionClassName="top-full left-0 mt-2"
            >
              <button
                onClick={onAddTimeRange}
                className="text-primary text-[11px] font-semibold hover:underline"
              >
                + Add Range
              </button>
            </HoverInfo>
          </div>
          {peakTimeRanges.length === 0 && (
            <div className="text-xs text-slate-400">No custom ranges added.</div>
          )}
          <div className="space-y-2">
            {peakTimeRanges.map((range) => (
              <div key={range.id} className="flex items-center gap-2">
                <input
                  type="time"
                  value={range.start}
                  onChange={(event) => onUpdateTimeRange(range.id, 'start', event.target.value)}
                  className="floating-input text-xs"
                />
                <span className="text-xs text-slate-400">to</span>
                <input
                  type="time"
                  value={range.end}
                  onChange={(event) => onUpdateTimeRange(range.id, 'end', event.target.value)}
                  className="floating-input text-xs"
                />
                <button
                  onClick={() => onRemoveTimeRange(range.id)}
                  className="text-xs text-slate-400 hover:text-secondary"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-slate-400">
            Multiple ranges are supported. SUMO demand will be sized for the peak window length.
          </p>
        </div>
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">6. RTO State Code *</label>
        <HoverInfo
          title="RTO State Code"
          status={stateCode ? `Current: ${stateCode}` : 'Current: Auto-filled'}
          description="Used to pull regional vehicle mix ratios (two-wheelers, buses, trucks) for demand calibration."
          example="KA for Karnataka (Bengaluru), MH for Maharashtra."
          positionClassName="top-full left-0 mt-2"
        >
          <input
            type="text"
            value={stateCode}
            onChange={(event) => onStateCodeChange(event.target.value)}
            placeholder="KA"
            maxLength={3}
            className="floating-input text-sm uppercase tracking-widest"
          />
        </HoverInfo>
        <p className="text-[11px] text-slate-400">
          Auto-filled from selected location and used to infer vehicle mix from regional RTO stats.
        </p>
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">6b. Heavy Vehicle Split</label>
        <HoverInfo
          title="Heavy vehicle split"
          status={heavySplitEnabled ? `Current: Bus ${busShare}% / Truck ${truckShare}%` : 'Current: Default split'}
          description="Overrides the bus/truck ratio used when commercial + multi-axle traffic is detected."
          example="Set higher truck share for freight corridors or logistics zones."
          positionClassName="top-full left-0 mt-2"
        >
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={heavySplitEnabled}
              onChange={(event) => onHeavySplitEnabledChange(event.target.checked)}
            />
            Override bus/truck ratio
          </label>
        </HoverInfo>
        <div className={`space-y-2 ${heavySplitEnabled ? '' : 'opacity-60 pointer-events-none'}`}>
          <HoverInfo
            title="Bus/Truck slider"
            status={`Current: Bus ${busShare}% / Truck ${truckShare}%`}
            description="Balances heavy vehicle demand between buses and trucks in SUMO."
            example="Increase bus share for transit hubs; increase truck share for freight zones."
            positionClassName="top-full left-0 mt-2"
          >
            <input
              type="range"
              min={0}
              max={100}
              value={busShare}
              onChange={(event) => onBusShareChange(Number(event.target.value))}
              className="w-full glass-range"
            />
          </HoverInfo>
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>Bus: {busShare}%</span>
            <span>Truck: {truckShare}%</span>
          </div>
        </div>
        <div className="space-y-2">
          <HoverInfo
            title="Truck access policy"
            status={`Current: ${heavyPolicyMode.replace('_', ' ')}`}
            description="Adjusts truck share during daytime peak windows. Useful for city restrictions or night-only freight."
            example="Night-only: reduces truck share during morning/evening peaks."
            positionClassName="top-full left-0 mt-2"
          >
            <div className="grid grid-cols-3 gap-2">
              {[
                { key: 'standard', label: 'Standard' },
                { key: 'peak_restricted', label: 'Peak Limited' },
                { key: 'night_only', label: 'Night Only' },
              ].map((option) => (
                <button
                  key={option.key}
                  onClick={() => onHeavyPolicyModeChange(option.key as HeavyPolicyMode)}
                  className={`w-full px-3 py-2 rounded-xl text-[11px] font-semibold border transition-colors ${heavyPolicyMode === option.key
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
                    }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </HoverInfo>
          <HoverInfo
            title="Truck daytime factor"
            status={`Current: ${Math.round(truckDayFactor * 100)}% of trucks during daytime peaks`}
            description="Fine-tunes how much truck traffic is allowed during daytime peaks when restrictions apply."
            example="Set to 20% if trucks are largely banned in city core during peak hours."
            positionClassName="top-full left-0 mt-2"
          >
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={truckDayFactor}
              onChange={(event) => onTruckDayFactorChange(Number(event.target.value))}
              className="w-full glass-range"
            />
          </HoverInfo>
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>Daytime trucks: {Math.round(truckDayFactor * 100)}%</span>
            <span>Policy: {heavyPolicyMode.replace('_', ' ')}</span>
          </div>
        </div>
        <p className="text-[11px] text-slate-400">
          Defaults to 25% bus / 75% truck for commercial + multi-axle vehicles.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">7. Growth</label>
          <div className="glass-tile p-2 flex items-center justify-between gap-2">
            <button
              type="button"
              className="h-7 w-7 rounded-lg border border-white/50 bg-white/70 text-slate-700 font-bold"
              onClick={() => onFutureGrowthChange(Math.max(0, futureGrowth - 1))}
            >
              -
            </button>
            <input
              type="number"
              value={futureGrowth}
              min={0}
              max={100}
              onChange={(event) => onFutureGrowthChange(Math.max(0, Math.min(100, Number(event.target.value) || 0)))}
              className="floating-input text-center font-mono py-1 px-2 h-8"
            />
            <button
              type="button"
              className="h-7 w-7 rounded-lg border border-white/50 bg-white/70 text-slate-700 font-bold"
              onClick={() => onFutureGrowthChange(Math.min(100, futureGrowth + 1))}
            >
              +
            </button>
          </div>
        </div>
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Notes</label>
          <textarea
            value={userDescription}
            onChange={(event) => onUserDescriptionChange(event.target.value)}
            className="floating-input text-xs min-h-[44px]"
            placeholder="Add context for Gemini analysis"
          />
          <HoverInfo
            title="Notes Attachments"
            status={notesDocumentIds.length > 0 ? `Current: ${notesDocumentIds.length} selected` : 'Current: none selected'}
            description="Attach supporting documents to notes so report generation can use them as additional context."
            example="Upload turning-count PDFs, drawings, or field images and select them here."
            positionClassName="top-full right-0 mt-2"
          >
            <label className="flex items-center gap-2 text-[11px] font-semibold text-slate-600 cursor-pointer">
              <Upload size={12} /> Upload notes document
              <input
                type="file"
                accept=".zip,.pdf,.png,.jpg,.jpeg,.csv,.geojson,.json"
                className="hidden"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) onUpload(file);
                }}
              />
            </label>
          </HoverInfo>
          {documents.length > 0 && (
            <div className="space-y-1 max-h-20 overflow-y-auto panel-scroll">
              {documents.slice(0, 8).map((doc) => (
                <label key={`notes-${doc.id}`} className="flex items-center gap-2 text-[11px] text-slate-600">
                  <input
                    type="checkbox"
                    checked={notesDocumentIds.includes(doc.id)}
                    onChange={() => onToggleNotesDocumentId(doc.id)}
                  />
                  <span className="truncate">{doc.filename}</span>
                </label>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="glass-tile p-4 space-y-2">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Video Calibration (Optional)</label>
        <div className="text-[11px] text-slate-500">
          Upload a short clip to estimate observed flow and fit SUMO driver parameters. Calibration runs asynchronously.
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-[11px] font-semibold text-slate-600 cursor-pointer">
            <Upload size={12} /> Upload drone footage
            <input
              type="file"
              accept=".mp4,.mov,.avi,.mkv,video/*"
              className="hidden"
              disabled={calibrationBusy}
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void handleCalibrationUpload(file);
              }}
            />
          </label>
          {calibrationId && (
            <label className="flex items-center gap-2 text-[11px] text-slate-600">
              <input
                type="checkbox"
                checked={useCalibration}
                onChange={(event) => onUseCalibrationChange(event.target.checked)}
              />
              Use calibration for next run
            </label>
          )}
          {calibrationId && (
            <button
              type="button"
              className="text-[11px] rounded-lg border border-white/50 bg-white/70 px-2 py-1 text-slate-700 hover:bg-white/90"
              onClick={() => {
                onCalibrationIdChange(null);
                onUseCalibrationChange(false);
                setCalibrationStatus(null);
                setCalibrationObservedFlow(null);
                setCalibrationError(null);
              }}
            >
              Clear
            </button>
          )}
        </div>
        {calibrationId && (
          <div className="text-[11px] text-slate-600 font-mono">
            id={calibrationId} status={calibrationStatus || '--'} flow={calibrationObservedFlow ? Math.round(calibrationObservedFlow) : '--'} vph
          </div>
        )}
        {calibrationBusy && (
          <div className="text-[11px] text-slate-500">Uploading video and enqueueing calibration...</div>
        )}
        {calibrationError && (
          <div className="text-[11px] text-secondary">{calibrationError}</div>
        )}
      </div>
    </>
  );
};
