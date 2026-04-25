import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [CommonModule, RouterLink, RouterLinkActive],
  template: `
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark border-bottom border-secondary">
      <div class="container-fluid">
        <a class="navbar-brand" routerLink="/catalog">
          <i class="bi bi-book-half me-2"></i>Books Finder
        </a>
        <button class="navbar-toggler" type="button"
                data-bs-toggle="collapse" data-bs-target="#navbarContent">
          <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="navbarContent">
          <ul class="navbar-nav me-auto">
            <li class="nav-item">
              <a class="nav-link" routerLink="/catalog" routerLinkActive="active">
                <i class="bi bi-grid me-1"></i>Catálogo
              </a>
            </li>
            <li class="nav-item">
              <a class="nav-link" routerLink="/process" routerLinkActive="active">
                <i class="bi bi-cloud-upload me-1"></i>Procesar
              </a>
            </li>
            @if (auth.isAdmin) {
              <li class="nav-item">
                <a class="nav-link" routerLink="/admin" routerLinkActive="active">
                  <i class="bi bi-shield-check me-1"></i>Admin
                </a>
              </li>
            }
          </ul>
          <div class="d-flex align-items-center gap-2">
            @if (user()) {
              <img [src]="user()!.avatar_url || 'assets/avatar-default.svg'"
                   class="rounded-circle" width="32" height="32"
                   [alt]="user()!.display_name">
              <span class="text-secondary small">{{ user()!.email }}</span>
              <button class="btn btn-sm btn-outline-secondary" (click)="logout()">
                <i class="bi bi-box-arrow-right"></i>
              </button>
            }
          </div>
        </div>
      </div>
    </nav>
  `,
})
export class NavbarComponent {
  auth = inject(AuthService);
  user = this.auth.currentUser;

  async logout() {
    await this.auth.logout();
  }
}
