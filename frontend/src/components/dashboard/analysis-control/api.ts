import { buildApiUrl } from '../../../lib/api';
import type { AnalysisBatchJob, ConsolidatedReportMeta } from '../../../types/dashboard';

export interface AnalysisCreateResponse {
  job_id: string;
  status: string;
  created_at: string;
}

export interface BatchCreateResponse {
  jobs: AnalysisBatchJob[];
  count: number;
}

export interface ConsolidatedCreatePayload {
  points: Array<{ job_id: string; location_label: string }>;
  include_annexes?: boolean;
}

const parseErrorResponse = async (response: Response, fallback: string): Promise<string> => {
  try {
    const json = await response.json();
    return json?.detail || json?.message || fallback;
  } catch (_) {
    try {
      const text = await response.text();
      return text || fallback;
    } catch (_) {
      return fallback;
    }
  }
};

export const submitSingleAnalysis = async (
  payload: Record<string, unknown>,
): Promise<AnalysisCreateResponse> => {
  const response = await fetch(buildApiUrl('/api/v1/analysis'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(await parseErrorResponse(response, `Analysis failed (${response.status})`));
  }

  return response.json();
};

export const submitBatchAnalysis = async (
  payload: Record<string, unknown>,
): Promise<BatchCreateResponse> => {
  const response = await fetch(buildApiUrl('/api/v1/analysis/batch'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(await parseErrorResponse(response, `Batch analysis failed (${response.status})`));
  }

  return response.json();
};

export const fetchResultPayload = async (jobId: string): Promise<any> => {
  const response = await fetch(buildApiUrl(`/api/v1/results/${jobId}`), {
    headers: { Accept: 'application/json' },
  });

  if (!response.ok) {
    throw new Error(await parseErrorResponse(response, `Failed to fetch results (${response.status})`));
  }
  return response.json();
};

export const fetchJobStatus = async (jobId: string): Promise<any> => {
  const response = await fetch(buildApiUrl(`/api/v1/analysis/${jobId}`), {
    headers: { Accept: 'application/json' },
  });

  if (!response.ok) {
    throw new Error(await parseErrorResponse(response, `Failed to fetch status (${response.status})`));
  }
  return response.json();
};

export const createConsolidatedReport = async (
  payload: ConsolidatedCreatePayload,
): Promise<ConsolidatedReportMeta> => {
  const response = await fetch(buildApiUrl('/api/v1/results/consolidated'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(await parseErrorResponse(response, `Failed to build consolidated report (${response.status})`));
  }
  return response.json();
};
