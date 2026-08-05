import { Component, input, output } from '@angular/core';

import { PipelineRun, PipelineRunDetail, PipelineRunStatus } from '../../../core/models/drone.model';

const STATUS_LABEL: Record<PipelineRunStatus, string> = {
  started: 'Running',
  completed: 'Completed',
  failed: 'Failed',
};

@Component({
  selector: 'app-pipeline-panel',
  templateUrl: './pipeline-panel.html',
  styleUrl: './pipeline-panel.scss',
})
export class PipelinePanel {
  runs = input.required<PipelineRun[]>();
  running = input(false);
  lastRun = input<PipelineRunDetail | null>(null);
  runPipeline = output<void>();

  protected statusLabel(status: PipelineRunStatus): string {
    return STATUS_LABEL[status];
  }

  protected formatStarted(iso: string | null): string {
    if (!iso) {
      return '—';
    }
    return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }

  protected formatDuration(seconds: number | null): string {
    return seconds === null ? '—' : `${seconds.toFixed(2)}s`;
  }
}
