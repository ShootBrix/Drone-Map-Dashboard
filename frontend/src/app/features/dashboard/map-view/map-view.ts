import {
  AfterViewInit,
  Component,
  ElementRef,
  Injector,
  OnDestroy,
  ViewChild,
  effect,
  inject,
  input,
  output,
} from '@angular/core';
import { LngLatBounds, Map as MapLibreMap, Marker, Popup, type StyleSpecification } from 'maplibre-gl';

import { DroneRecord, DroneStatus } from '../../../core/models/drone.model';

const INITIAL_CENTER: [number, number] = [34.85, 31.5];
const INITIAL_ZOOM = 6.5;
const LOW_BATTERY_THRESHOLD = 20;
const FIT_BOUNDS_PADDING = 48;

const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';

const OSM_STYLE: StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      maxzoom: 19,
      attribution: OSM_ATTRIBUTION,
    },
  },
  layers: [
    {
      id: 'osm-tiles',
      type: 'raster',
      source: 'osm',
    },
  ],
};

const STATUS_LABEL: Record<DroneStatus, string> = {
  active: 'Active',
  landed: 'Landed',
  lost_signal: 'Lost signal',
};

@Component({
  selector: 'app-map-view',
  templateUrl: './map-view.html',
  styleUrl: './map-view.scss',
})
export class MapView implements AfterViewInit, OnDestroy {
  drones = input.required<DroneRecord[]>();
  selectedDroneId = input<string | null>(null);
  markerClick = output<string>();

  @ViewChild('mapContainer', { static: true })
  private readonly mapContainerRef!: ElementRef<HTMLDivElement>;

  private readonly injector = inject(Injector);

  private map?: MapLibreMap;
  private readonly markers = new Map<string, Marker>();
  private lastFitKey = '';

  ngAfterViewInit(): void {
    this.map = new MapLibreMap({
      container: this.mapContainerRef.nativeElement,
      style: OSM_STYLE,
      center: INITIAL_CENTER,
      zoom: INITIAL_ZOOM,
    });

    // Reconciles markers whenever `drones()` changes; deliberately not a
    // dependency of `selectedDroneId()` so selecting a drone never re-runs
    // marker add/remove/fit-bounds logic.
    effect(() => this.syncMarkers(this.drones()), { injector: this.injector });

    // Purely a visual highlight toggle - kept as its own effect so it never
    // triggers the marker reconciliation above.
    effect(() => this.syncSelection(this.selectedDroneId()), { injector: this.injector });
  }

  ngOnDestroy(): void {
    for (const marker of this.markers.values()) {
      marker.remove();
    }
    this.markers.clear();
    this.map?.remove();
  }

  private syncMarkers(drones: DroneRecord[]): void {
    if (!this.map) {
      return;
    }

    const seenIds = new Set<string>();

    for (const drone of drones) {
      seenIds.add(drone.drone_id);
      const existing = this.markers.get(drone.drone_id);

      if (existing) {
        existing.setLngLat([drone.longitude, drone.latitude]);
        this.applyMarkerAppearance(existing.getElement(), drone);
        existing.setPopup(this.createPopup(drone));
      } else {
        const marker = this.createMarker(drone);
        marker.addTo(this.map);
        this.markers.set(drone.drone_id, marker);
      }
    }

    for (const [droneId, marker] of this.markers) {
      if (!seenIds.has(droneId)) {
        marker.remove();
        this.markers.delete(droneId);
      }
    }

    this.maybeFitBounds(drones, seenIds);
  }

  private syncSelection(selectedId: string | null): void {
    for (const [droneId, marker] of this.markers) {
      marker.getElement().classList.toggle('drone-marker--selected', droneId === selectedId);
    }
  }

  private maybeFitBounds(drones: DroneRecord[], seenIds: Set<string>): void {
    if (!this.map) {
      return;
    }

    if (seenIds.size === 0) {
      this.lastFitKey = '';
      return;
    }

    const key = [...seenIds].sort().join(',');
    if (key === this.lastFitKey) {
      return;
    }
    this.lastFitKey = key;

    const bounds = new LngLatBounds();
    for (const drone of drones) {
      bounds.extend([drone.longitude, drone.latitude]);
    }
    this.map.fitBounds(bounds, { padding: FIT_BOUNDS_PADDING, maxZoom: 12, duration: 500 });
  }

  private createMarker(drone: DroneRecord): Marker {
    const element = document.createElement('div');
    this.applyMarkerAppearance(element, drone);

    const marker = new Marker({ element, anchor: 'center' })
      .setLngLat([drone.longitude, drone.latitude])
      .setPopup(this.createPopup(drone));

    marker.on('click', () => {
      // MapLibre doesn't close other markers' popups on its own; without this
      // an earlier popup stays open while a new one opens on top of it.
      this.closeOtherPopups(drone.drone_id);
      this.markerClick.emit(drone.drone_id);
    });

    return marker;
  }

  private closeOtherPopups(exceptDroneId: string): void {
    for (const [droneId, marker] of this.markers) {
      if (droneId === exceptDroneId) {
        continue;
      }
      const popup = marker.getPopup();
      if (popup?.isOpen()) {
        popup.remove();
      }
    }
  }

  private applyMarkerAppearance(element: HTMLElement, drone: DroneRecord): void {
    const isLowBattery = drone.battery_percent < LOW_BATTERY_THRESHOLD;

    // Toggle only our own classes here rather than overwriting `className`
    // wholesale — MapLibre stamps `maplibregl-marker` and an anchor class
    // (e.g. `maplibregl-marker-anchor-center`) onto this same element, and
    // those carry the `position: absolute` / transform-origin rules that
    // keep the marker pinned to its geographic point. Clobbering them on
    // every appearance update (e.g. after a filter change or pipeline run)
    // is what caused markers to drift off their true position.
    element.classList.add('drone-marker');
    for (const status of Object.keys(STATUS_LABEL) as DroneStatus[]) {
      element.classList.toggle(`drone-marker--${status}`, status === drone.status);
    }
    element.classList.toggle('drone-marker--low-battery', isLowBattery);

    const statusLabel = STATUS_LABEL[drone.status];
    element.title = isLowBattery
      ? `${drone.drone_id} — ${statusLabel} — low battery (${drone.battery_percent.toFixed(0)}%)`
      : `${drone.drone_id} — ${statusLabel}`;
  }

  private createPopup(drone: DroneRecord): Popup {
    return new Popup({ offset: 16, closeButton: true }).setDOMContent(this.buildPopupContent(drone));
  }

  private buildPopupContent(drone: DroneRecord): HTMLElement {
    const container = document.createElement('div');
    container.className = 'drone-popup';

    const heading = document.createElement('h3');
    heading.textContent = drone.drone_id;
    container.appendChild(heading);

    const list = document.createElement('dl');
    const rows: Array<[string, string]> = [
      ['Type', dashIfEmpty(drone.drone_type)],
      ['Operator', dashIfEmpty(drone.operator_id)],
      ['Altitude', `${drone.altitude_m.toFixed(1)} m`],
      ['Speed', drone.speed_kmh === null ? '—' : `${drone.speed_kmh.toFixed(1)} km/h`],
      ['Battery', `${drone.battery_percent.toFixed(0)}%`],
      ['Status', STATUS_LABEL[drone.status]],
      ['Last update', formatLocalTimestamp(drone.timestamp)],
    ];

    for (const [label, value] of rows) {
      const dt = document.createElement('dt');
      dt.textContent = label;
      const dd = document.createElement('dd');
      dd.textContent = value;
      list.append(dt, dd);
    }
    container.appendChild(list);

    return container;
  }
}

function dashIfEmpty(value: string | null): string {
  return value === null || value === '' ? '—' : value;
}

function formatLocalTimestamp(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}
