import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { Stats } from '../models/drone.model';

@Injectable({ providedIn: 'root' })
export class StatsApiService {
  private readonly http = inject(HttpClient);

  getStats(): Observable<Stats> {
    return this.http.get<Stats>(`${environment.apiBaseUrl}/stats`);
  }
}
