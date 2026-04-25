import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { toObservable } from '@angular/core/rxjs-interop';
import { filter, map, take } from 'rxjs/operators';
import { AuthService } from '../services/auth.service';

export const authGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);

  // Wait until Firebase resolves the auth state before deciding
  return toObservable(auth.loading).pipe(
    filter(loading => !loading),   // skip while still resolving
    take(1),
    map(() => {
      if (auth.currentUser()) return true;
      return router.createUrlTree(['/login']);
    })
  );
};
