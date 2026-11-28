import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  PolicyComparisonReport
} from '../models/policy.model';

@Injectable({
  providedIn: 'root'
})
export class PolicyService {

  private http = inject(HttpClient);

  getComparison(): Observable<PolicyComparisonReport> {

    return this.http.get<PolicyComparisonReport>(
      'comparison_report.json'
    );
  }
}