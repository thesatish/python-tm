import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { BehaviorSubject, catchError, filter, switchMap, take, throwError } from 'rxjs';
import { AuthService } from '../services/auth.service';

const PUBLIC_AUTH_PATHS = ['/auth/login', '/auth/signup', '/auth/token', '/auth/refresh'];

let isRefreshing = false;
const refreshedTokenSubject = new BehaviorSubject<string | null>(null);

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const authService = inject(AuthService);
  const isPublicAuth = PUBLIC_AUTH_PATHS.some((path) => req.url.includes(path));
  const token = authService.getAccessToken();

  const authReq =
    !isPublicAuth && token
      ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
      : req;

  return next(authReq).pipe(
    catchError((error: unknown) => {
      if (
        !(error instanceof HttpErrorResponse) ||
        error.status !== 401 ||
        isPublicAuth ||
        !authService.getRefreshToken()
      ) {
        return throwError(() => error);
      }

      if (!isRefreshing) {
        isRefreshing = true;
        refreshedTokenSubject.next(null);

        return authService.refreshTokens().pipe(
          switchMap((tokens) => {
            isRefreshing = false;
            refreshedTokenSubject.next(tokens.access_token);
            return next(
              req.clone({
                setHeaders: { Authorization: `Bearer ${tokens.access_token}` },
              }),
            );
          }),
          catchError((refreshErr) => {
            isRefreshing = false;
            refreshedTokenSubject.next(null);
            authService.logout(true);
            return throwError(() => refreshErr);
          }),
        );
      }

      return refreshedTokenSubject.pipe(
        filter((newToken): newToken is string => Boolean(newToken)),
        take(1),
        switchMap((newToken) =>
          next(req.clone({ setHeaders: { Authorization: `Bearer ${newToken}` } })),
        ),
      );
    }),
  );
};
