
import {
  Component,
  inject,
  signal,
  DestroyRef
} from '@angular/core';

import {
  FormBuilder,
  ReactiveFormsModule,
  Validators
} from '@angular/forms';

import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { JobService } from '../../core/services/job';

import {
  Job,
  GpuCount,
  JobPriority
} from '../../core/models/job.model';

@Component({
  selector: 'app-submit-job',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './submit-job.html',
  styleUrl: './submit-job.css'
})
export class SubmitJob {

  private fb = inject(FormBuilder);
  private service = inject(JobService);
  private destroyRef = inject(DestroyRef);

  loading = signal(false);
  error = signal('');
  submittedJob = signal<Job | null>(null);

  form = this.fb.nonNullable.group({
    team: [
      '',
      [
        Validators.required,
        Validators.maxLength(100),
        Validators.pattern(/\S/)
      ]
    ],
    gpus: this.fb.nonNullable.control<GpuCount>(
      1,
      Validators.required
    ),
    estimated_minutes: [
      10,
      [Validators.required, Validators.min(0.01)]
    ],
    priority: this.fb.nonNullable.control<JobPriority>(
      'normal'
    ),
    idempotency_key: [
      crypto.randomUUID(),
      [Validators.required, Validators.maxLength(255)]
    ]
  });

  submit(): void {

    if (this.form.invalid || this.loading()) {
      this.form.markAllAsTouched();
      return;
    }

    this.loading.set(true);
    this.error.set('');
    this.submittedJob.set(null);

    const data = this.form.getRawValue();
    data.team = data.team.trim();

    this.service.submitJob(data)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: job => this.submittedJob.set(job),
        error: err => {

          if (err.status === 409) {
            this.error.set(
              'This idempotency key belongs to a different job. ' +
              'Select New Job to generate a new key.'
            );
          } else {
            this.error.set(
              typeof err.error?.detail === 'string'
                ? err.error.detail
                : 'Unable to submit job. Please try again.'
            );
          }
        }
      });
  }

  newJob(): void {

    if (this.loading()) return;

    this.form.reset({
      team: '',
      gpus: 1,
      estimated_minutes: 10,
      priority: 'normal',
      idempotency_key: crypto.randomUUID()
    });

    this.submittedJob.set(null);
    this.error.set('');
  }
}
