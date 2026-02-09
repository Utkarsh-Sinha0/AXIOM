import { describe, expect, it } from 'vitest';
import {
  mapBackendStageToSchemaStage,
  toSchemaTimelineItem,
} from '../../utils/stageMapping';

describe('stageMapping', () => {
  it('maps known backend stages to schema stage labels', () => {
    expect(mapBackendStageToSchemaStage('FETCHING ROAD NETWORK').title).toBe('Data Ingestion');
    expect(mapBackendStageToSchemaStage('SUMO_SCENARIO_RUN').title).toBe('SUMO Simulation');
    expect(mapBackendStageToSchemaStage('cost estimation').title).toBe('Financial Analysis');
  });

  it('maps timeline item into schema-aware timeline item', () => {
    const item = toSchemaTimelineItem({
      id: '1',
      stage: 'VERIFYING COMPLIANCE',
      text: 'Checking IRC requirements',
      timestamp: '2026-02-08T00:00:00Z',
    });

    expect(item.schema_stage_title).toBe('Validation');
    expect(item.schema_stage_key).toBe('validation');
  });
});
