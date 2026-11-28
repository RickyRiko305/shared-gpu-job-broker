
import {
  Component,
  OnInit,
  inject,
  signal,
  computed,
  DestroyRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { MetricsService } from '../../core/services/metrics';
import { PerformanceMetrics } from '../../core/models/metrics.model';

@Component({
  selector: 'app-dashboard',
  imports: [CommonModule, RouterLink],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.css'
})
export class Dashboard implements OnInit {

  private service = inject(MetricsService);
  private destroyRef = inject(DestroyRef);

  metrics = signal<PerformanceMetrics | null>(null);
  loading = signal(false);
  error = signal('');

  teams = computed(() =>
    Object.entries(this.metrics()?.teams ?? {})
      .map(([name, data]) => ({ name, ...data }))
  );

  statuses = computed(() => {

    const jobs = this.metrics()?.jobs;

    return [
      {
        name: 'Succeeded',
        value: jobs?.succeeded ?? 0,
        color: '#16a34a'
      },
      {
        name: 'Running',
        value: jobs?.running ?? 0,
        color: '#2563eb'
      },
      {
        name: 'Queued',
        value: jobs?.queued ?? 0,
        color: '#d97706'
      },
      {
        name: 'Failed',
        value: jobs?.failed ?? 0,
        color: '#dc2626'
      },
      {
        name: 'Cancelled',
        value: jobs?.cancelled ?? 0,
        color: '#64748b'
      }
    ];
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {

    if (this.loading()) return;

    this.loading.set(true);
    this.error.set('');

    this.service.getSummary()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: data => this.metrics.set(data),
        error: () => this.error.set(
          'Unable to load dashboard metrics.'
        )
      });
  }

  percentage(value: number): number {

    const total = this.metrics()?.jobs.total ?? 0;

    return total > 0 ? value / total * 100 : 0;
  }

  minutes(seconds: number | null): string {

    return seconds == null
      ? 'N/A'
      : `${(seconds / 60).toFixed(2)} min`;
  }
}
