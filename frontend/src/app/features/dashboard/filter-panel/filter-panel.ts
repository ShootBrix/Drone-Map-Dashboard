import { Component, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { debounceTime, distinctUntilChanged, map } from 'rxjs';

import { DroneFilters, DroneStatus } from '../../../core/models/drone.model';

interface FilterFormValue {
  drone_type: string;
  status: string;
  operator_id: string;
  min_battery: number | null;
  from: string;
  to: string;
  latest_only: boolean;
}

const DEFAULT_FORM_VALUE: FilterFormValue = {
  drone_type: '',
  status: '',
  operator_id: '',
  min_battery: null,
  from: '',
  to: '',
  latest_only: true,
};

@Component({
  selector: 'app-filter-panel',
  imports: [ReactiveFormsModule],
  templateUrl: './filter-panel.html',
  styleUrl: './filter-panel.scss',
})
export class FilterPanel {
  readonly filtersChange = output<DroneFilters>();

  readonly dateRangeError = signal(false);

  readonly form = new FormGroup({
    drone_type: new FormControl(DEFAULT_FORM_VALUE.drone_type, { nonNullable: true }),
    status: new FormControl(DEFAULT_FORM_VALUE.status, { nonNullable: true }),
    operator_id: new FormControl(DEFAULT_FORM_VALUE.operator_id, { nonNullable: true }),
    min_battery: new FormControl<number | null>(DEFAULT_FORM_VALUE.min_battery),
    from: new FormControl(DEFAULT_FORM_VALUE.from, { nonNullable: true }),
    to: new FormControl(DEFAULT_FORM_VALUE.to, { nonNullable: true }),
    latest_only: new FormControl(DEFAULT_FORM_VALUE.latest_only, { nonNullable: true }),
  });

  constructor() {
    this.form.valueChanges
      .pipe(
        debounceTime(300),
        map((raw) => this.toFilters(raw)),
        distinctUntilChanged((a, b) => JSON.stringify(a) === JSON.stringify(b)),
        takeUntilDestroyed(),
      )
      .subscribe((filters) => {
        if (filters !== null) {
          this.filtersChange.emit(filters);
        }
      });
  }

  clearFilters(): void {
    this.form.reset(DEFAULT_FORM_VALUE);
  }

  /** Converts empty strings to `undefined` and validates the date range. */
  private toFilters(raw: Partial<FilterFormValue>): DroneFilters | null {
    const from = raw.from || undefined;
    const to = raw.to || undefined;

    if (from !== undefined && to !== undefined && from > to) {
      this.dateRangeError.set(true);
      return null;
    }
    this.dateRangeError.set(false);

    return {
      drone_type: raw.drone_type || undefined,
      status: (raw.status || undefined) as DroneStatus | undefined,
      operator_id: raw.operator_id || undefined,
      min_battery: raw.min_battery ?? undefined,
      from,
      to,
      latest_only: raw.latest_only ?? true,
    };
  }
}
