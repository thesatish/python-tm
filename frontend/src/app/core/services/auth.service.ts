import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, of, tap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import { MessageResponse } from '../models/api.models';
import {
  AuthResponse,
  ChangePasswordRequest,
  LoginRequest,
  SignupRequest,
  TokenResponse,
  User,
} from '../models/auth.models';

const ACCESS_TOKEN_KEY = 'taskflow_access_token';
const REFRESH_TOKEN_KEY = 'taskflow_refresh_token';
const USER_KEY = 'taskflow_user';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly baseUrl = `${environment.apiUrl}/auth`;

  readonly currentUser = signal<User | null>(this.readStoredUser());
  readonly accessToken = signal<string | null>(this.readStorage(ACCESS_TOKEN_KEY));
  readonly isAuthenticated = computed(() => Boolean(this.accessToken()));

  signup(payload: SignupRequest): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${this.baseUrl}/signup`, payload)
      .pipe(tap((res) => this.persistSession(res)));
  }

  login(payload: LoginRequest): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${this.baseUrl}/login`, payload)
      .pipe(tap((res) => this.persistSession(res)));
  }

  refreshTokens(): Observable<TokenResponse> {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) {
      return throwError(() => new Error('No refresh token available.'));
    }
    return this.http
      .post<TokenResponse>(`${this.baseUrl}/refresh`, { refresh_token: refreshToken })
      .pipe(
        tap((tokens) => this.persistTokens(tokens)),
        catchError((err) => {
          this.clearSession();
          return throwError(() => err);
        }),
      );
  }

  loadCurrentUser(): Observable<User | null> {
    if (!this.accessToken()) {
      return of(null);
    }
    return this.http.get<User>(`${this.baseUrl}/me`).pipe(
      tap((user) => {
        this.currentUser.set(user);
        this.writeStorage(USER_KEY, JSON.stringify(user));
      }),
      catchError(() => of(null)),
    );
  }

  changePassword(payload: ChangePasswordRequest): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.baseUrl}/change-password`, payload);
  }

  uploadAvatar(file: File): Observable<User> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<User>(`${this.baseUrl}/me/avatar`, formData).pipe(
      tap((user) => {
        this.currentUser.set(user);
        this.writeStorage(USER_KEY, JSON.stringify(user));
      }),
    );
  }

  deleteAvatar(): Observable<User> {
    return this.http.delete<User>(`${this.baseUrl}/me/avatar`).pipe(
      tap((user) => {
        this.currentUser.set(user);
        this.writeStorage(USER_KEY, JSON.stringify(user));
      }),
    );
  }

  resolveAvatarUrl(avatarUrl: string | null | undefined): string | null {
    if (!avatarUrl) return null;
    if (/^https?:\/\//i.test(avatarUrl)) return avatarUrl;
    if (/^https?:\/\//i.test(environment.apiUrl)) {
      const origin = new URL(environment.apiUrl).origin;
      return `${origin}${avatarUrl.startsWith('/') ? '' : '/'}${avatarUrl}`;
    }
    return avatarUrl;
  }

  logout(redirect = true): void {
    this.clearSession();
    if (redirect) {
      void this.router.navigate(['/login']);
    }
  }

  getAccessToken(): string | null {
    return this.accessToken();
  }

  getRefreshToken(): string | null {
    return this.readStorage(REFRESH_TOKEN_KEY);
  }

  private persistSession(res: AuthResponse): void {
    this.persistTokens(res);
    this.currentUser.set(res.user);
    this.writeStorage(USER_KEY, JSON.stringify(res.user));
  }

  private persistTokens(tokens: TokenResponse): void {
    this.accessToken.set(tokens.access_token);
    this.writeStorage(ACCESS_TOKEN_KEY, tokens.access_token);
    this.writeStorage(REFRESH_TOKEN_KEY, tokens.refresh_token);
  }

  private clearSession(): void {
    this.accessToken.set(null);
    this.currentUser.set(null);
    this.removeStorage(ACCESS_TOKEN_KEY);
    this.removeStorage(REFRESH_TOKEN_KEY);
    this.removeStorage(USER_KEY);
  }

  private readStoredUser(): User | null {
    const raw = this.readStorage(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  }

  private readStorage(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  private writeStorage(key: string, value: string): void {
    try {
      localStorage.setItem(key, value);
    } catch {
      // Ignore storage quota errors in restricted environments
    }
  }

  private removeStorage(key: string): void {
    try {
      localStorage.removeItem(key);
    } catch {
      // Ignore storage errors
    }
  }
}
