import { Component, OnInit, inject, signal } from '@angular/core';

import { DroneApiService } from '../../core/api/drone-api.service';
import { DroneFilters, DroneRecord } from '../../core/models/drone.model';
import { MapView } from './map-view/map-view';

const DEFAULT_FILTERS: DroneFilters = { latest_only: true };

@Component({
  selector: 'app-dashboard',
  imports: [MapView],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
})
export class Dashboard implements OnInit {
  private readonly droneApi = inject(DroneApiService);

  readonly drones = signal<DroneRecord[]>([]);
  readonly total = signal(0);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly selectedDroneId = signal<string | null>(null);

  private lastFilters: DroneFilters = DEFAULT_FILTERS;

  ngOnInit(): void {
    this.loadDrones(DEFAULT_FILTERS);
  }

  loadDrones(filters: DroneFilters): void {
    this.lastFilters = filters;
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
    this.loadDrones(this.lastFilters);
  }

  protected onMarkerClick(droneId: string): void {
    this.selectedDroneId.set(droneId);
  }
}
