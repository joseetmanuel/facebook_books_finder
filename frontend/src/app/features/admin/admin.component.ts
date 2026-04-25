import { Component, inject, signal, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/services/api.service';
import { AllowedUser } from '../../core/models';

@Component({
  selector: 'app-admin',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './admin.component.html',
})
export class AdminComponent implements OnInit {
  private api = inject(ApiService);

  allowlist = signal<AllowedUser[]>([]);
  loading = signal(true);
  error = signal<string | null>(null);
  success = signal<string | null>(null);

  newEmail = signal('');
  newRole = signal<'user' | 'admin'>('user');
  addLoading = signal(false);

  ngOnInit() {
    this.loadAllowlist();
  }

  loadAllowlist() {
    this.loading.set(true);
    this.api.getAllowlist().subscribe({
      next: list => { this.allowlist.set(list); this.loading.set(false); },
      error: () => { this.error.set('Error cargando allowlist'); this.loading.set(false); },
    });
  }

  addUser() {
    const email = this.newEmail().trim().toLowerCase();
    if (!email) return;
    this.addLoading.set(true);
    this.error.set(null);
    this.api.addToAllowlist(email, this.newRole()).subscribe({
      next: () => {
        this.newEmail.set('');
        this.addLoading.set(false);
        this.success.set(`${email} agregado.`);
        setTimeout(() => this.success.set(null), 3000);
        this.loadAllowlist();
      },
      error: err => {
        this.error.set(err.error?.detail ?? 'Error al agregar.');
        this.addLoading.set(false);
      },
    });
  }

  revokeUser(email: string) {
    if (!confirm(`¿Revocar acceso a ${email}?`)) return;
    this.api.removeFromAllowlist(email).subscribe({
      next: () => {
        this.success.set(`${email} revocado.`);
        setTimeout(() => this.success.set(null), 3000);
        this.loadAllowlist();
      },
      error: err => this.error.set(err.error?.detail ?? 'Error al revocar.'),
    });
  }
}
