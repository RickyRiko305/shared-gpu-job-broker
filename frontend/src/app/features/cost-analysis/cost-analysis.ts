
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
import { CostSummary } from '../../core/models/metrics.model';

@Component({
  selector: 'app-cost-analysis',
  imports: [CommonModule],
  templateUrl: './cost-analysis.html',
  styleUrl: './cost-analysis.css'
})
export class CostAnalysis implements OnInit {

  private service = inject(MetricsService);
  private destroyRef = inject(DestroyRef);

  summary = signal<CostSummary | null>(null);
  loading = signal(false);
  error = signal('');

  teamCosts = computed(() =>
    Object.entries(this.summary()?.team_costs ?? {})
      .map(([team, cost]) => ({ team, cost }))
      .sort((a, b) => b.cost - a.cost)
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {

    if (this.loading()) return;

    this.loading.set(true);
    this.error.set('');

    this.service.getCost()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: data => this.summary.set(data),
        error: () => this.error.set(
          'Unable to load infrastructure costs.'
        )
      });
  }

  percentage(cost: number): number {

    const total = this.summary()?.total_cost ?? 0;

    return total > 0 ? cost / total * 100 : 0;
  }
}
