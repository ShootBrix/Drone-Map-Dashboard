import { Component, OnInit, inject, signal } from '@angular/core';
import { finalize } from 'rxjs';

import { DroneApiService } from '../../core/api/drone-api.service';
import { PipelineApiService } from '../../core/api/pipeline-api.service';
import { StatsApiService } from '../../core/api/stats-api.service';
import {
  DroneFilters,
  DroneRecord,
  PipelineRun,
  PipelineRunDetail,
  Stats,
} from '../../core/models/drone.model';
import { FilterPanel } from './filter-panel/filter-panel';
import { MapView } from './map-view/map-view';
import { PipelinePanel } from './pipeline-panel/pipeline-panel';

const DEFAULT_FILTERS: DroneFilters = { latest_only: true };

@Component({
  selector: 'app-dashboard',
  imports: [MapView, FilterPanel, PipelinePanel],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
})
export class Dashboard implements OnInit {
  private readonly droneApi = inject(DroneApiService);
  private readonly pipelineApi = inject(PipelineApiService);
  private readonly statsApi = inject(StatsApiService);

  readonly drones = signal<DroneRecord[]>([]);
  readonly total = signal(0);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly selectedDroneId = signal<string | null>(null);

  readonly runs = signal<PipelineRun[]>([]);
  readonly running = signal(false);
  readonly lastRun = signal<PipelineRunDetail | null>(null);
  readonly currentFilters = signal<DroneFilters>(DEFAULT_FILTERS);
  readonly stats = signal<Stats | null>(null);

  ngOnInit(): void {
    this.loadDrones(this.currentFilters());
    this.loadRuns();
    this.loadStats();
  }

  loadDrones(filters: DroneFilters): void {
    this.loading.set(true);
    this.error.set(null);

    this.droneApi.listDrones(filters).subscribe({
      next: (result) => {
        this.drones.set(result.items);
        this.total.set(result.total);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Could not load drones. Check that the backend is running and try again.');
        this.loading.set(false);
      },
    });
  }

  protected retry(): void {
    this.loadDrones(this.currentFilters());
  }

  protected onMarkerClick(droneId: string): void {
    this.selectedDroneId.set(droneId);
  }

  protected onFiltersChange(filters: DroneFilters): void {
    this.currentFilters.update((current) => ({ ...current, ...filters }));
    this.loadDrones(this.currentFilters());
  }

  protected onRunPipeline(): void {
    this.running.set(true);

    this.pipelineApi
      .runPipeline()
      .pipe(finalize(() => this.running.set(false)))
      .subscribe({
        next: (result) => {
          this.lastRun.set(result);
          this.loadDrones(this.currentFilters());
          this.loadRuns();
          this.loadStats();
        },
        error: () => {
          this.error.set('Pipeline run failed to reach the backend. Check that it is running and try again.');
        },
      });
  }

  private loadRuns(): void {
    this.pipelineApi.listRuns().subscribe({
      next: (runs) => this.runs.set(runs),
      // Non-fatal: the map and filters remain usable even if run history fails to load.
      error: () => undefined,
    });
  }

  private loadStats(): void {
    this.statsApi.getStats().subscribe({
      next: (stats) => this.stats.set(stats),
      // Non-fatal: header stats are supplementary to the main map view.
      error: () => undefined,
    });
  }
}
