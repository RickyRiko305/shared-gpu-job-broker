
import {
  Component,
  OnInit,
  inject,
  signal,
  computed,
  DestroyRef
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { JobService } from '../../core/services/job';
import { Job } from '../../core/models/job.model';

@Component({
  selector: 'app-job-queue',
  imports: [CommonModule, FormsModule],
  templateUrl: './job-queue.html',
  styleUrl: './job-queue.css'
})
export class JobQueue implements OnInit {

  private service = inject(JobService);
  private destroyRef = inject(DestroyRef);

  jobs = signal<Job[]>([]);
  loading = signal(false);
  error = signal('');

  search = signal('');
  selectedTeam = signal('');
  selectedStatus = signal('');
  selectedPriority = signal('');

  selectedJob = signal<Job | null>(null);

  teams = computed(() =>
    [...new Set(this.jobs().map(job => job.team))].sort()
  );

  filteredJobs = computed(() => {

    const search = this.search().trim().toLowerCase();

    return this.jobs()
      .filter(job => {

        const matchesSearch =
          !search ||
          String(job.id).includes(search) ||
          job.team.toLowerCase().includes(search) ||
          job.idempotency_key.toLowerCase().includes(search);

        return matchesSearch &&
          (!this.selectedTeam() ||
            job.team === this.selectedTeam()) &&
          (!this.selectedStatus() ||
            job.status === this.selectedStatus()) &&
          (!this.selectedPriority() ||
            job.priority === this.selectedPriority());

      })
      .sort((a, b) => b.id - a.id);
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {

    if (this.loading()) return;

    this.loading.set(true);
    this.error.set('');

    this.service.getJobs()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: jobs => {

          this.jobs.set(jobs);

          const selectedId = this.selectedJob()?.id;

          if (selectedId != null) {
            this.selectedJob.set(
              jobs.find(job => job.id === selectedId) ?? null
            );
          }
        },
        error: () => this.error.set('Unable to load jobs.')
      });
  }

  clearFilters(): void {
    this.search.set('');
    this.selectedTeam.set('');
    this.selectedStatus.set('');
    this.selectedPriority.set('');
  }
}
