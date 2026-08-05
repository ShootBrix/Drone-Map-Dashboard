import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { DroneDetail, DroneFilters, PaginatedDrones } from '../models/drone.model';

@Injectable({ providedIn: 'root' })
export class DroneApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiBaseUrl}/drones`;

  listDrones(filters: DroneFilters = {}): Observable<PaginatedDrones> {
    return this.http.get<PaginatedDrones>(this.baseUrl, { params: toHttpParams(filters) });
  }

  getDrone(droneId: string): Observable<DroneDetail> {
    return this.http.get<DroneDetail>(`${this.baseUrl}/${encodeURIComponent(droneId)}`);
  }
}

/** Omits null/undefined/empty-string values so unset filters never hit the wire. */
function toHttpParams(filters: DroneFilters): HttpParams {
  let params = new HttpParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === null || value === undefined || value === '') {
      continue;
    }
    params = params.set(key, String(value));
  }
  return params;
}
