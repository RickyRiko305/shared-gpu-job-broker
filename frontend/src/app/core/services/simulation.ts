
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';

import {
  SimulationTime,
  SimulationAdvanceResponse,
  SchedulerResponse
} from '../models/simulation.model';

@Injectable({
  providedIn: 'root'
})
export class SimulationService {

  private http = inject(HttpClient);

  private apiUrl = `${environment.apiUrl}/simulation`;

  getTime(): Observable<SimulationTime> {
    return this.http.get<SimulationTime>(
      `${this.apiUrl}/time`
    );
  }

  advanceTime(
    seconds: number
  ): Observable<SimulationAdvanceResponse> {

    return this.http.post<SimulationAdvanceResponse>(
      `${this.apiUrl}/advance`,
      { seconds }
    );
  }

  runScheduler(): Observable<SchedulerResponse> {

    return this.http.post<SchedulerResponse>(
      `${this.apiUrl}/run-scheduler`,
      {}
    );
  }
}
