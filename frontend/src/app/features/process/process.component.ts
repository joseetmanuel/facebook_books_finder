import { Component, inject, signal, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { Job } from '../../core/models';

interface ActiveJob {
  job: Job;
  intervalId: ReturnType<typeof setInterval>;
}

@Component({
  selector: 'app-process',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './process.component.html',
})
export class ProcessComponent implements OnDestroy {
  private api = inject(ApiService);

  singleUrl = signal('');
  singleLoading = signal(false);
  singleError = signal<string | null>(null);

  batchFile = signal<File | null>(null);
  batchLoading = signal(false);
  batchError = signal<string | null>(null);

  activeJobs = signal<Job[]>([]);
  private pollers = new Map<string, ReturnType<typeof setInterval>>();

  // ── Single URL ────────────────────────────────────────────────────────────
  onSingleSubmit() {
    const url = this.singleUrl().trim();
    if (!url) return;
    this.singleLoading.set(true);
    this.singleError.set(null);
    this.api.processSingle(url).subscribe({
      next: res => {
        this.singleUrl.set('');
        this.singleLoading.set(false);
        this.startPolling(res.job_id);
      },
      error: err => {
        this.singleError.set(err.error?.detail ?? 'Error al enviar la URL.');
        this.singleLoading.set(false);
      },
    });
  }

  // ── Batch upload ──────────────────────────────────────────────────────────
  onFileChange(event: Event) {
    const input = event.target as HTMLInputElement;
    this.batchFile.set(input.files?.[0] ?? null);
  }

  onBatchSubmit() {
    const file = this.batchFile();
    if (!file) return;
    this.batchLoading.set(true);
    this.batchError.set(null);
    this.api.processBatch(file).subscribe({
      next: res => {
        this.batchFile.set(null);
        this.batchLoading.set(false);
        this.startPolling(res.job_id);
      },
      error: err => {
        this.batchError.set(err.error?.detail ?? 'Error al subir el archivo.');
        this.batchLoading.set(false);
      },
    });
  }

  // ── Job polling ───────────────────────────────────────────────────────────
  startPolling(jobId: string) {
    // Load initial state
    this.api.getJob(jobId).subscribe(job => {
      this.activeJobs.update(jobs => [job, ...jobs]);
    });

    const interval = setInterval(() => {
      this.api.getJob(jobId).subscribe(job => {
        this.activeJobs.update(jobs => jobs.map(j => j.id === jobId ? job : j));
        if (['completed', 'failed', 'cancelled'].includes(job.status)) {
          clearInterval(interval);
          this.pollers.delete(jobId);
        }
      });
    }, 3000);

    this.pollers.set(jobId, interval);
  }

  cancelJob(jobId: string) {
    this.api.cancelJob(jobId).subscribe(() => {
      this.activeJobs.update(jobs =>
        jobs.map(j => j.id === jobId ? { ...j, status: 'cancelled' as any } : j)
      );
      const interval = this.pollers.get(jobId);
      if (interval) { clearInterval(interval); this.pollers.delete(jobId); }
    });
  }

  progressPercent(job: Job): number {
    if (job.total_items === 0) return 0;
    return Math.round(((job.completed_items + job.failed_items) / job.total_items) * 100);
  }

  statusClass(status: string): string {
    return {
      pending: 'text-secondary',
      processing: 'text-primary',
      completed: 'text-success',
      failed: 'text-danger',
      cancelled: 'text-warning',
    }[status] ?? 'text-secondary';
  }

  statusIcon(status: string): string {
    return {
      pending: 'bi-hourglass',
      processing: 'bi-arrow-repeat',
      completed: 'bi-check-circle-fill',
      failed: 'bi-x-circle-fill',
      cancelled: 'bi-slash-circle',
    }[status] ?? 'bi-circle';
  }

  isTerminal(status: string): boolean {
    return ['completed', 'failed', 'cancelled'].includes(status);
  }

  ngOnDestroy() {
    this.pollers.forEach(i => clearInterval(i));
  }
}
