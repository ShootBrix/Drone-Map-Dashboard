import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { PipelineRun, PipelineRunDetail } from '../models/drone.model';

@Injectable({ providedIn: 'root' })
export class PipelineApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiBaseUrl}/pipeline`;

  runPipeline(source: 'json' | 'csv' = 'json'): Observable<PipelineRunDetail> {
    const params = new HttpParams().set('source', source);
    return this.http.post<PipelineRunDetail>(`${this.baseUrl}/run`, null, { params });
  }

  listRuns(): Observable<PipelineRun[]> {
    return this.http.get<PipelineRun[]>(`${this.baseUrl}/runs`);
  }
}
