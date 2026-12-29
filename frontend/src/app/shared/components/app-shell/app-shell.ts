import { Component, OnInit, computed, effect, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { ToastService } from '../../../core/services/toast.service';

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <div class="shell">
      <aside class="sidebar">
        <div class="sidebar-brand">
          <div class="brand-mark">T</div>
          <div>
            <div class="brand-name">TaskFlow</div>
            <div class="brand-sub">FastAPI + MongoDB</div>
          </div>
        </div>

        <nav class="nav" aria-label="Primary navigation">
          <a routerLink="/tasks" routerLinkActive="active" class="nav-item">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="16" rx="2" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            Tasks
          </a>
          <a routerLink="/settings" routerLinkActive="active" class="nav-item">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="8" r="4" />
              <path d="M4 20c1.5-4 5-6 8-6s6.5 2 8 6" />
            </svg>
            Account
          </a>
          <a href="http://localhost:8000/docs" target="_blank" rel="noopener noreferrer" class="nav-item">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M14 3h7v7" />
              <path d="M10 14 21 3" />
              <path d="M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5" />
            </svg>
            Swagger Docs
          </a>
        </nav>

        <div class="sidebar-footer">
          <div class="user-card">
            @if (avatarUrl(); as src) {
              <img
                [src]="src"
                [alt]="(user()?.full_name || 'User') + ' avatar'"
                class="avatar avatar-img"
                (error)="onAvatarError()"
              />
            } @else {
              <div class="avatar">{{ initials() }}</div>
            }
            <div class="user-meta">
              <div class="user-name">{{ user()?.full_name || 'User' }}</div>
              <div class="user-email">{{ user()?.email || '' }}</div>
            </div>
          </div>
          <button type="button" class="btn btn-secondary btn-sm logout-btn" (click)="signOut()">
            Sign out
          </button>
        </div>
      </aside>

      <main class="main">
        <router-outlet />
      </main>
    </div>
  `,
  styles: `
    .shell {
      display: grid;
      grid-template-columns: 248px minmax(0, 1fr);
      min-height: 100vh;
    }

    .sidebar {
      background: var(--surface);
      border-right: 1px solid var(--border);
      padding: 1.25rem 1rem;
      display: flex;
      flex-direction: column;
      position: sticky;
      top: 0;
      height: 100vh;
    }

    .sidebar-brand {
      display: flex;
      align-items: center;
      gap: 0.65rem;
      padding: 0 0.35rem 1.25rem;
      border-bottom: 1px solid var(--border);
    }

    .brand-sub {
      font-size: 11px;
      color: var(--text-muted);
      line-height: 1.1;
    }

    .nav {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      margin-top: 1rem;
      flex: 1;
    }

    .nav-item {
      display: flex;
      align-items: center;
      gap: 0.65rem;
      padding: 0.6rem 0.7rem;
      border-radius: var(--radius-sm);
      color: var(--text-secondary);
      font-weight: 500;
      transition: background-color 0.15s ease, color 0.15s ease;

      &:hover {
        text-decoration: none;
        background: var(--surface-muted);
        color: var(--text);
      }

      &.active {
        background: var(--primary-soft);
        color: var(--primary);
      }
    }

    .sidebar-footer {
      border-top: 1px solid var(--border);
      padding-top: 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.7rem;
    }

    .user-card {
      display: flex;
      align-items: center;
      gap: 0.65rem;
      min-width: 0;
    }

    .avatar {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      background: var(--primary-soft);
      color: var(--primary);
      font-weight: 600;
      font-size: 12px;
      display: grid;
      place-items: center;
      flex-shrink: 0;
    }

    .avatar-img {
      object-fit: cover;
      border: 1px solid var(--border);
    }

    .user-meta {
      min-width: 0;
    }

    .user-name {
      font-size: 13px;
      font-weight: 600;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .user-email {
      font-size: 11.5px;
      color: var(--text-muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .logout-btn {
      width: 100%;
    }

    .main {
      padding: 1.75rem 2rem;
      max-width: 1240px;
      width: 100%;
      margin: 0 auto;
    }

    @media (max-width: 860px) {
      .shell {
        grid-template-columns: 1fr;
      }

      .sidebar {
        position: static;
        height: auto;
        border-right: none;
        border-bottom: 1px solid var(--border);
        padding: 0.9rem 1rem;
      }

      .sidebar-brand {
        padding-bottom: 0.75rem;
      }

      .nav {
        flex-direction: row;
        flex-wrap: wrap;
        margin-top: 0.75rem;
      }

      .sidebar-footer {
        flex-direction: row;
        align-items: center;
        justify-content: space-between;
        margin-top: 0.75rem;
        padding-top: 0.75rem;
      }

      .logout-btn {
        width: auto;
      }

      .main {
        padding: 1.15rem 1rem;
      }
    }
  `,
})
export class AppShell implements OnInit {
  private readonly authService = inject(AuthService);
  private readonly toastService = inject(ToastService);

  protected readonly user = this.authService.currentUser;
  private readonly avatarLoadFailed = signal(false);
  protected readonly avatarUrl = computed(() => {
    if (this.avatarLoadFailed()) return null;
    return this.authService.resolveAvatarUrl(this.user()?.avatar_url);
  });
  protected readonly initials = computed(() => {
    const name = this.user()?.full_name?.trim() || 'U';
    return name
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() || '')
      .join('');
  });

  constructor() {
    effect(() => {
      // Reset fallback when the user uploads a new avatar URL
      this.user()?.avatar_url;
      this.avatarLoadFailed.set(false);
    });
  }

  protected onAvatarError(): void {
    this.avatarLoadFailed.set(true);
  }

  ngOnInit(): void {
    // Refresh profile in background so stale localStorage stays accurate
    this.authService.loadCurrentUser().subscribe();
  }

  protected signOut(): void {
    this.toastService.info('You have been signed out.');
    this.authService.logout(true);
  }
}
