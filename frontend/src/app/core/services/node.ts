import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { GpuNode } from '../models/node.model';

@Injectable({
  providedIn: 'root'
})
export class NodeService {

  private http = inject(HttpClient);

  getNodes(): Observable<GpuNode[]> {
    return this.http.get<GpuNode[]>(
      `${environment.apiUrl}/nodes`
    );
  }
}