
import {
  Component,
  OnInit,
  inject,
  signal,
  DestroyRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

import { Observable, finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { SimulationService } from '../../core/services/simulation';

@Component({
  selector: 'app-simulation',
  imports: [CommonModule, FormsModule],
  templateUrl: './simulation.html',
  styleUrl: './simulation.css'
})
export class Simulation implements OnInit {

  private service = inject(SimulationService);
  private destroyRef = inject(DestroyRef);

  currentTime = signal<number | null>(null);

  busy = signal(false);
  error = signal('');
  message = signal('');

  customMinutes = signal<number | null>(10);

  ngOnInit(): void {
    this.refreshTime();
  }

  private execute(
    request: Observable<{ current_time: number }>,
    successMessage: string
  ): void {

    if (this.busy()) return;

    this.busy.set(true);
    this.error.set('');
    this.message.set('');

    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(false))
      )
      .subscribe({
        next: response => {
          this.currentTime.set(response.current_time);
          this.message.set(successMessage);
        },
        error: () => {
          this.error.set(
            'Simulation request failed. Refresh the clock ' +
            'before retrying.'
          );
        }
      });
  }

  refreshTime(): void {
    this.execute(this.service.getTime(), '');
  }

  advance(seconds: number): void {

    if (
      !Number.isInteger(seconds) ||
      seconds <= 0 ||
      seconds > 604800
    ) {
      this.error.set(
        'Duration must be between 1 second and 7 days.'
      );
      return;
    }

    this.execute(
      this.service.advanceTime(seconds),
      `Simulation advanced by ${seconds} seconds.`
    );
  }

  advanceCustom(): void {

    const minutes = this.customMinutes();

    if (minutes == null) {
      this.error.set('Enter a valid duration.');
      return;
    }

    this.advance(Math.round(minutes * 60));
  }

  runScheduler(): void {

    this.execute(
      this.service.runScheduler(),
      'Scheduler executed successfully.'
    );
  }
}
