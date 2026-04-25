import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AllowedUser, Book, Category, Job, JobItem, Video } from '../models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  private base = environment.apiUrl;

  // ── Videos ──────────────────────────────────────────────────────────────────
  getVideos(params: { category_id?: number; q?: string; page?: number; page_size?: number } = {}): Observable<Video[]> {
    let p = new HttpParams();
    if (params.category_id != null) p = p.set('category_id', params.category_id);
    if (params.q) p = p.set('q', params.q);
    if (params.page) p = p.set('page', params.page);
    if (params.page_size) p = p.set('page_size', params.page_size);
    return this.http.get<Video[]>(`${this.base}/videos`, { params: p });
  }

  getVideo(id: string): Observable<Video> {
    return this.http.get<Video>(`${this.base}/videos/${id}`);
  }

  deleteVideo(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/videos/${id}`);
  }

  // ── Books ───────────────────────────────────────────────────────────────────
  getBooks(params: { q?: string; page?: number; page_size?: number } = {}): Observable<Book[]> {
    let p = new HttpParams();
    if (params.q) p = p.set('q', params.q);
    if (params.page) p = p.set('page', params.page);
    if (params.page_size) p = p.set('page_size', params.page_size);
    return this.http.get<Book[]>(`${this.base}/books`, { params: p });
  }

  // ── Categories ──────────────────────────────────────────────────────────────
  getCategories(): Observable<Category[]> {
    return this.http.get<Category[]>(`${this.base}/categories`);
  }

  // ── Process ─────────────────────────────────────────────────────────────────
  processSingle(url: string): Observable<{ job_id: string; status: string; total_items: number }> {
    return this.http.post<any>(`${this.base}/process/single`, { url });
  }

  processBatch(file: File): Observable<{ job_id: string; status: string; total_items: number }> {
    const fd = new FormData();
    fd.append('file', file);
    return this.http.post<any>(`${this.base}/process/batch`, fd);
  }

  // ── Jobs ────────────────────────────────────────────────────────────────────
  getJobs(page = 1, page_size = 20): Observable<Job[]> {
    const p = new HttpParams().set('page', page).set('page_size', page_size);
    return this.http.get<Job[]>(`${this.base}/jobs`, { params: p });
  }

  getJob(id: string): Observable<Job> {
    return this.http.get<Job>(`${this.base}/jobs/${id}`);
  }

  getJobItems(id: string): Observable<JobItem[]> {
    return this.http.get<JobItem[]>(`${this.base}/jobs/${id}/items`);
  }

  cancelJob(id: string): Observable<void> {
    return this.http.post<void>(`${this.base}/jobs/${id}/cancel`, {});
  }

  // ── Admin ───────────────────────────────────────────────────────────────────
  getAllowlist(): Observable<AllowedUser[]> {
    return this.http.get<AllowedUser[]>(`${this.base}/admin/allowlist`);
  }

  addToAllowlist(email: string, role = 'user'): Observable<AllowedUser> {
    return this.http.post<AllowedUser>(`${this.base}/admin/allowlist`, { email, role });
  }

  removeFromAllowlist(email: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/admin/allowlist/${encodeURIComponent(email)}`);
  }
}
