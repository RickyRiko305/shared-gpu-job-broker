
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

import { PolicyService } from '../../core/services/policy';

import {
  PolicyComparisonReport
} from '../../core/models/policy.model';

@Component({
  selector: 'app-policy-comparison',
  imports: [CommonModule],
  templateUrl: './policy-comparison.html',
  styleUrl: './policy-comparison.css'
})
export class PolicyComparison implements OnInit {

  private service = inject(PolicyService);
  private destroyRef = inject(DestroyRef);

  report = signal<PolicyComparisonReport | null>(null);

  loading = signal(false);
  error = signal('');

  teams = computed(() =>
    Object.entries(this.report()?.teams ?? {})
      .map(([name, data]) => ({ name, ...data }))
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {

    if (this.loading()) return;

    this.loading.set(true);
    this.error.set('');

    this.service.getComparison()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: data => this.report.set(data),
        error: () => this.error.set(
          'Unable to load comparison_report.json. ' +
          'Ensure the file exists in the public directory.'
        )
      });
  }

  format(value: number | null): string {

    return value == null
      ? 'N/A'
      : value.toLocaleString('en-US', {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2
        });
  }

  policyLabel(policy: string): string {

    const labels: Record<string, string> = {
      round_robin: 'Round Robin',
      fifo: 'FIFO',
      equal: 'Equal',
      not_applicable: 'N/A'
    };

    return labels[policy] ?? policy;
  }

  barWidth(
    value: number | null,
    other: number | null
  ): number {

    const maximum = Math.max(value ?? 0, other ?? 0);

    return maximum > 0
      ? (value ?? 0) / maximum * 100
      : 0;
  }
}
