import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  Auth, GoogleAuthProvider, User as FirebaseUser,
  onAuthStateChanged, signInWithPopup, signOut,
} from '@angular/fire/auth';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { User } from '../models';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private auth = inject(Auth);
  private http = inject(HttpClient);
  private router = inject(Router);

  readonly currentUser = signal<User | null>(null);
  readonly loading = signal(true);

  constructor() {
    onAuthStateChanged(this.auth, async (fbUser: FirebaseUser | null) => {
      if (fbUser) {
        try {
          const user = await this.fetchMe(fbUser);
          this.currentUser.set(user);
        } catch {
          this.currentUser.set(null);
        }
      } else {
        this.currentUser.set(null);
      }
      this.loading.set(false);
    });
  }

  async loginWithGoogle(): Promise<void> {
    const provider = new GoogleAuthProvider();
    await signInWithPopup(this.auth, provider);
    // onAuthStateChanged picks up the new user and calls fetchMe
  }

  async logout(): Promise<void> {
    await signOut(this.auth);
    this.currentUser.set(null);
    this.router.navigate(['/login']);
  }

  async getToken(): Promise<string | null> {
    const fbUser = this.auth.currentUser;
    if (!fbUser) return null;
    return fbUser.getIdToken();
  }

  get isAdmin(): boolean {
    return this.currentUser()?.role === 'admin';
  }

  private async fetchMe(fbUser: FirebaseUser): Promise<User> {
    const token = await fbUser.getIdToken();
    return firstValueFrom(
      this.http.get<User>(`${environment.apiUrl}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      })
    );
  }
}
