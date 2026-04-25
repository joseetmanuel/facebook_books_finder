import { Component, Input, Output, EventEmitter, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ApiService } from '../../../core/services/api.service';
import { Video, Book } from '../../../core/models';

@Component({
  selector: 'app-video-modal',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="modal d-block modal-video" tabindex="-1" (click)="onBackdrop($event)">
      <div class="modal-dialog modal-lg modal-dialog-centered" (click)="$event.stopPropagation()">
        <div class="modal-content">
          <div class="modal-header border-secondary py-2">
            <div class="ms-auto d-flex gap-2">
              <button class="btn btn-sm btn-outline-danger" (click)="onDelete()">
                <i class="bi bi-trash"></i>
              </button>
              <button class="btn btn-sm btn-outline-secondary" (click)="close.emit()">
                <i class="bi bi-x-lg"></i>
              </button>
            </div>
          </div>
          <div class="modal-body p-2">
            <div class="row g-3">
              <!-- Video player -->
              <div class="col-12 col-md-5">
                @if (video.signed_url) {
                  <video [src]="video.signed_url" controls autoplay muted
                         class="w-100 rounded" style="max-height: 60vh; object-fit: contain;"></video>
                } @else {
                  <div class="d-flex align-items-center justify-content-center bg-dark rounded"
                       style="height: 300px;">
                    <i class="bi bi-exclamation-circle text-secondary" style="font-size:2rem;"></i>
                  </div>
                }
              </div>
              <!-- Info -->
              <div class="col-12 col-md-7">
                <h6 class="text-secondary small mb-1">Resumen</h6>
                <p class="small">{{ video.summary }}</p>
                <h6 class="text-secondary small mb-1 mt-3">Duración</h6>
                <p class="small">{{ formatDuration(video.duration_seconds) }}</p>
                @if (books().length > 0) {
                  <h6 class="text-secondary small mb-1 mt-3">
                    <i class="bi bi-book me-1"></i>Libros mencionados
                  </h6>
                  <ul class="list-unstyled mb-0">
                    @for (b of books(); track b.id) {
                      <li class="mb-1">
                        <a [href]="amazonUrl(b)" target="_blank" rel="noopener"
                           class="text-warning text-decoration-none small">
                          <i class="bi bi-cart me-1"></i>{{ b.title }}
                          @if (b.author) {
                            <span class="text-secondary"> — {{ b.author }}</span>
                          }
                        </a>
                      </li>
                    }
                  </ul>
                }
                <div class="mt-3">
                  <a [href]="video.source_url" target="_blank" rel="noopener"
                     class="btn btn-sm btn-outline-secondary">
                    <i class="bi bi-box-arrow-up-right me-1"></i>Ver original
                  </a>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div class="modal-backdrop fade show"></div>
  `,
})
export class VideoModalComponent {
  @Input({ required: true }) video!: Video;
  @Output() close = new EventEmitter<void>();
  @Output() delete = new EventEmitter<string>();

  books = signal<Book[]>([]);

  onBackdrop(e: Event) {
    if ((e.target as Element).classList.contains('modal')) {
      this.close.emit();
    }
  }

  onDelete() {
    this.delete.emit(this.video.id);
    this.close.emit();
  }

  formatDuration(secs: number): string {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  }

  amazonUrl(b: Book): string {
    return b.amazon_url || `https://www.amazon.com/s?k=${encodeURIComponent(b.title)}`;
  }
}
