import { Component, inject, signal, computed, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { Category, Video, Book } from '../../core/models';
import { VideoModalComponent } from './video-modal/video-modal.component';

@Component({
  selector: 'app-catalog',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, VideoModalComponent],
  templateUrl: './catalog.component.html',
})
export class CatalogComponent implements OnInit {
  private api = inject(ApiService);

  categories = signal<Category[]>([]);
  videos = signal<Video[]>([]);
  books = signal<Book[]>([]);

  activeTab = signal<'videos' | 'books'>('videos');
  activeCategoryId = signal<number | null>(null);
  searchQuery = signal('');
  loadingVideos = signal(false);
  loadingBooks = signal(false);
  selectedVideo = signal<Video | null>(null);

  // pagination
  videoPage = signal(1);
  bookPage = signal(1);
  pageSize = 24;
  hasMoreVideos = signal(true);
  hasMoreBooks = signal(true);

  ngOnInit() {
    this.api.getCategories().subscribe(cats => {
      this.categories.set(cats);
    });
    this.loadVideos();
    this.loadBooks();
  }

  selectCategory(id: number | null) {
    this.activeCategoryId.set(id);
    this.videoPage.set(1);
    this.videos.set([]);
    this.hasMoreVideos.set(true);
    this.loadVideos();
  }

  onVideoSearch(q: string) {
    this.searchQuery.set(q);
    this.videoPage.set(1);
    this.videos.set([]);
    this.hasMoreVideos.set(true);
    this.loadVideos();
  }

  loadVideos() {
    this.loadingVideos.set(true);
    this.api.getVideos({
      category_id: this.activeCategoryId() ?? undefined,
      q: this.searchQuery() || undefined,
      page: this.videoPage(),
      page_size: this.pageSize,
    }).subscribe({
      next: vids => {
        this.videos.update(prev => [...prev, ...vids]);
        this.hasMoreVideos.set(vids.length === this.pageSize);
        this.loadingVideos.set(false);
      },
      error: () => this.loadingVideos.set(false),
    });
  }

  loadMoreVideos() {
    this.videoPage.update(p => p + 1);
    this.loadVideos();
  }

  loadBooks(q?: string) {
    this.loadingBooks.set(true);
    this.api.getBooks({ q, page: this.bookPage(), page_size: this.pageSize }).subscribe({
      next: bks => {
        this.books.update(prev => [...prev, ...bks]);
        this.hasMoreBooks.set(bks.length === this.pageSize);
        this.loadingBooks.set(false);
      },
      error: () => this.loadingBooks.set(false),
    });
  }

  loadMoreBooks() {
    this.bookPage.update(p => p + 1);
    this.loadBooks();
  }

  openVideo(v: Video) {
    this.selectedVideo.set(v);
  }

  closeModal() {
    this.selectedVideo.set(null);
  }

  deleteVideo(id: string) {
    if (!confirm('¿Eliminar este video?')) return;
    this.api.deleteVideo(id).subscribe(() => {
      this.videos.update(vids => vids.filter(v => v.id !== id));
    });
  }

  getCategoryName(id: number): string {
    return this.categories().find(c => c.id === id)?.display_name ?? '';
  }

  getCategoryIcon(id: number): string {
    return this.categories().find(c => c.id === id)?.icon_class ?? 'bi-collection';
  }

  formatDuration(secs: number): string {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  }

  amazonSearch(title: string): string {
    return `https://www.amazon.com/s?k=${encodeURIComponent(title)}&tag=fbf-books-20`;
  }
}
