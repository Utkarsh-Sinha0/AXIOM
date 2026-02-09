import React from 'react';
import { useCorridorStore } from '../stores/useCorridorStore';
import type { BatchPointReport } from '../types/dashboard';
import {
  createConsolidatedReport,
  fetchJobStatus,
  fetchResultPayload,
} from '../components/dashboard/analysis-control/api';
import { summarizePeriodicTrafficGenerators } from '../components/dashboard/analysis-control/payloadBuilders';

const POLL_INTERVAL_MS = 3500;

const safeNumber = (value: unknown): number | null => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

export const useAnalysisJobSync = (): void => {
  const {
    activeJobId,
    batchJobIds,
    analysisStatus,
    setAnalysisStatus,
    setAnalysisRunning,
    setAnalysisError,
    setReportData,
    setReportMeta,
    setBatchAggregateReportData,
    setConsolidatedReportMeta,
  } = useCorridorStore();

  const loadedResultsRef = React.useRef<Record<string, any>>({});
  const consolidatedKeyRef = React.useRef<string | null>(null);

  // Clear cached results whenever a new analysis run begins so stale data
  // from a previous analysis is never served.
  React.useEffect(() => {
    if (analysisStatus === 'running') {
      loadedResultsRef.current = {};
      consolidatedKeyRef.current = null;
    }
  }, [analysisStatus]);

  React.useEffect(() => {
    if (analysisStatus !== 'running') {
      consolidatedKeyRef.current = null;
      return;
    }
    let cancelled = false;

    const loadResult = async (jobId: string): Promise<any | null> => {
      if (loadedResultsRef.current[jobId]) {
        return loadedResultsRef.current[jobId];
      }
      try {
        const payload = await fetchResultPayload(jobId);
        loadedResultsRef.current[jobId] = payload;
        return payload;
      } catch (_) {
        return null;
      }
    };

    const syncSingle = async () => {
      if (!activeJobId) return;
      try {
        const status = await fetchJobStatus(activeJobId);
        if (cancelled) return;

        if (status?.status === 'completed') {
          const payload = await loadResult(activeJobId);
          if (payload) {
            setReportData(payload.report_data ? {
              ...payload.report_data,
              geometry_svgs: payload.geometry_svgs || payload.report_data?.geometry_svgs || {},
            } : null);
            setReportMeta({
              compliance_score: payload.compliance_score ?? null,
              summary: payload.summary ?? '',
              pdf_url: payload.pdf_url ?? null,
            });
          }
          setAnalysisStatus('completed');
          setAnalysisRunning(false);
          setAnalysisError(null);
        } else if (status?.status === 'failed') {
          setAnalysisStatus('failed');
          setAnalysisRunning(false);
          setAnalysisError(status?.error_message || 'Analysis failed.');
        }
      } catch (error: any) {
        if (!cancelled) {
          setAnalysisError(error?.message || 'Status sync failed.');
        }
      }
    };

    const syncBatch = async () => {
      if (!batchJobIds.length) return;

      const statusRows = await Promise.all(batchJobIds.map(async (job) => {
        try {
          const status = await fetchJobStatus(job.job_id);
          return { job, status };
        } catch (_) {
          return { job, status: null };
        }
      }));
      if (cancelled) return;

      const completedRows = statusRows.filter((row) => row.status?.status === 'completed');
      const failedRows = statusRows.filter((row) => row.status?.status === 'failed');
      const pointReports: BatchPointReport[] = [];

      for (const row of completedRows) {
        const result = await loadResult(row.job.job_id);
        if (!result) continue;

        pointReports.push({
          point_index: row.job.point_index,
          job_id: row.job.job_id,
          location_label: (row.job as any).location_label || `J${row.job.point_index + 1}`,
          report_data: result.report_data ? {
            ...result.report_data,
            geometry_svgs: result.geometry_svgs || result.report_data?.geometry_svgs || {},
          } : null,
          report_meta: {
            compliance_score: result.compliance_score ?? null,
            summary: result.summary ?? '',
            pdf_url: result.pdf_url ?? null,
          },
        });
      }

      const sortedReports = pointReports.sort((a, b) => a.point_index - b.point_index);
      if (sortedReports.length > 0) {
        const first = sortedReports[0];
        setReportData(first.report_data);
        setReportMeta(first.report_meta);
      }

      const metricValues = sortedReports.map((item) => item.report_data?.impact_summary || {});
      const averageMetric = (key: string): number | null => {
        if (metricValues.length === 0) return null;
        const vals = metricValues.map((item) => safeNumber(item?.[key])).filter((v): v is number => v !== null);
        if (vals.length === 0) return null;
        const total = vals.reduce((sum, current) => sum + current, 0);
        return Number((total / vals.length).toFixed(2));
      };

      setBatchAggregateReportData({
        point_count: batchJobIds.length,
        summary: sortedReports.length
          ? `Completed ${sortedReports.length}/${batchJobIds.length} selected locations.`
          : `Running synchronized analysis for ${batchJobIds.length} selected locations.`,
        metrics: {
          delay_reduction_pct: averageMetric('delay_reduction_pct'),
          accident_reduction_pct: averageMetric('accident_reduction_pct'),
          queue_reduction_pct: averageMetric('queue_reduction_pct'),
          throughput_gain_pct: averageMetric('throughput_gain_pct'),
        },
        periodic_traffic_generators: summarizePeriodicTrafficGenerators(sortedReports),
        point_reports: sortedReports,
      });

      if (completedRows.length === batchJobIds.length) {
        const consolidatedKey = sortedReports.map((point) => point.job_id).join('|');
        if (consolidatedKeyRef.current !== consolidatedKey && sortedReports.length > 1) {
          consolidatedKeyRef.current = consolidatedKey;
          try {
            const consolidated = await createConsolidatedReport({
              points: sortedReports.map((point) => ({
                job_id: point.job_id,
                location_label: point.location_label,
              })),
              include_annexes: true,
            });
            setConsolidatedReportMeta(consolidated);
          } catch (_) {
            setConsolidatedReportMeta(null);
          }
        }
        setAnalysisStatus('completed');
        setAnalysisRunning(false);
        setAnalysisError(null);
      } else if (failedRows.length > 0 && completedRows.length + failedRows.length === batchJobIds.length) {
        setAnalysisStatus('failed');
        setAnalysisRunning(false);
        setAnalysisError('One or more batch jobs failed. Review per-point results.');
      }
    };

    const sync = async () => {
      if (batchJobIds.length > 0) {
        await syncBatch();
      } else {
        await syncSingle();
      }
    };

    void sync();
    const intervalId = window.setInterval(() => {
      void sync();
    }, POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [
    activeJobId,
    batchJobIds,
    analysisStatus,
    setAnalysisError,
    setAnalysisRunning,
    setAnalysisStatus,
    setBatchAggregateReportData,
    setConsolidatedReportMeta,
    setReportData,
    setReportMeta,
  ]);
};
