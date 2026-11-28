import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';

import {
  PerformanceMetrics,
  CostSummary
} from '../models/metrics.model';

@Injectable({
  providedIn: 'root'
})
export class MetricsService {

  private http = inject(HttpClient);

  private apiUrl = `${environment.apiUrl}/metrics`;

  getSummary(): Observable<PerformanceMetrics> {
    return this.http.get<PerformanceMetrics>(
      `${this.apiUrl}/summary`
    );
  }

  getCost(): Observable<CostSummary> {
    return this.http.get<CostSummary>(
      `${this.apiUrl}/cost`
    );
  }
}