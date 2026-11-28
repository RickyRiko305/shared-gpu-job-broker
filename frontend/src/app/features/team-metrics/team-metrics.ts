
import {
  Component,
  OnInit,
  inject,
  signal,
  computed,
  DestroyRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { MetricsService } from '../../core/services/metrics';
import { PerformanceMetrics } from '../../core/models/metrics.model';

@Component({
  selector: 'app-team-metrics',
  imports: [CommonModule],
  templateUrl: './team-metrics.html',
  styleUrl: './team-metrics.css'
})
export class TeamMetrics implements OnInit {

  private service = inject(MetricsService);
  private destroyRef = inject(DestroyRef);

  metrics = signal<PerformanceMetrics | null>(null);
  loading = signal(false);
  error = signal('');

  teams = computed(() =>
    Object.entries(this.metrics()?.teams ?? {})
      .map(([name, data]) => ({ name, ...data }))
      .sort((a, b) => a.name.localeCompare(b.name))
  );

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
          'Unable to load team metrics.'
        )
      });
  }

  minutes(seconds: number | null): string {

    return seconds == null
      ? 'N/A'
      : (seconds / 60).toFixed(2);
  }
}
