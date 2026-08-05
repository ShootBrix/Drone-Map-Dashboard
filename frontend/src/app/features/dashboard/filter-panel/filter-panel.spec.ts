import { ComponentFixture, TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { DroneFilters } from '../../../core/models/drone.model';
import { FilterPanel } from './filter-panel';

describe('FilterPanel', () => {
  let fixture: ComponentFixture<FilterPanel>;
  let component: FilterPanel;
  let emitted: DroneFilters[];

  beforeEach(async () => {
    vi.useFakeTimers();

    await TestBed.configureTestingModule({
      imports: [FilterPanel],
    }).compileComponents();

    fixture = TestBed.createComponent(FilterPanel);
    component = fixture.componentInstance;
    emitted = [];
    component.filtersChange.subscribe((value) => emitted.push(value));
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('converts empty form values to undefined instead of emitting empty strings', () => {
    component.form.patchValue({ operator_id: 'OP-123' });
    vi.advanceTimersByTime(300);

    component.form.patchValue({ operator_id: '' });
    vi.advanceTimersByTime(300);

    expect(emitted.length).toBe(2);
    const last = emitted[emitted.length - 1];
    expect(last.operator_id).toBeUndefined();
    expect(last.drone_type).toBeUndefined();
    expect(last.status).toBeUndefined();
    expect(last.from).toBeUndefined();
    expect(last.to).toBeUndefined();
  });

  it('debounces rapid changes into a single emission', () => {
    component.form.patchValue({ operator_id: 'O' });
    vi.advanceTimersByTime(100);
    component.form.patchValue({ operator_id: 'OP' });
    vi.advanceTimersByTime(100);
    component.form.patchValue({ operator_id: 'OP-123' });
    vi.advanceTimersByTime(300);

    expect(emitted.length).toBe(1);
    expect(emitted[0].operator_id).toBe('OP-123');
  });

  it('does not emit and flags an error when from is after to', () => {
    component.form.patchValue({ from: '2026-08-10', to: '2026-08-01' });
    vi.advanceTimersByTime(300);

    expect(emitted.length).toBe(0);
    expect(component.dateRangeError()).toBe(true);
  });

  it('clears the error and resumes emitting once the range is fixed', () => {
    component.form.patchValue({ from: '2026-08-10', to: '2026-08-01' });
    vi.advanceTimersByTime(300);
    expect(emitted.length).toBe(0);

    component.form.patchValue({ to: '2026-08-15' });
    vi.advanceTimersByTime(300);

    expect(component.dateRangeError()).toBe(false);
    expect(emitted.length).toBe(1);
    expect(emitted[0].from).toBe('2026-08-10');
    expect(emitted[0].to).toBe('2026-08-15');
  });

  it('resets to defaults and emits empty filters on clear', () => {
    component.form.patchValue({ operator_id: 'OP-123', min_battery: 50, latest_only: false });
    vi.advanceTimersByTime(300);
    emitted.length = 0;

    component.clearFilters();
    vi.advanceTimersByTime(300);

    expect(emitted.length).toBe(1);
    expect(emitted[0]).toEqual({
      drone_type: undefined,
      status: undefined,
      operator_id: undefined,
      min_battery: undefined,
      from: undefined,
      to: undefined,
      latest_only: true,
    });
  });
});
