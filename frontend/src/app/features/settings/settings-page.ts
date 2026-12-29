import { DatePipe } from '@angular/common';
import { Component, computed, effect, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { parseApiError } from '../../core/utils/error.utils';

const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

@Component({
  selector: 'app-settings-page',
  imports: [ReactiveFormsModule, DatePipe],
  template: `
    <header class="page-header">
      <h1>Account Settings</h1>
      <p class="subtitle">Manage your profile picture, account details, and password.</p>
    </header>

    <div class="settings-grid">
      <section class="card panel">
        <h2>Profile</h2>

        @if (avatarError()) {
          <div class="alert alert-error" role="alert">{{ avatarError() }}</div>
        }

        <div
          class="avatar-uploader"
          [class.dragging]="isDragging()"
          (dragover)="onDragOver($event)"
          (dragleave)="isDragging.set(false)"
          (drop)="onDrop($event)"
        >
          @if (avatarUrl(); as src) {
            <img
              [src]="src"
              [alt]="(user()?.full_name || 'User') + ' profile picture'"
              class="avatar-preview avatar-preview-img"
              (error)="avatarLoadFailed.set(true)"
            />
          } @else {
            <div class="avatar-preview">{{ initials() }}</div>
          }

          <div class="avatar-controls">
            <div class="avatar-buttons">
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                [disabled]="avatarBusy()"
                (click)="fileInput.click()"
              >
                @if (uploadingAvatar()) {
                  <span class="spinner"></span>
                  Uploading...
                } @else {
                  {{ avatarUrl() ? 'Change photo' : 'Upload photo' }}
                }
              </button>

              @if (user()?.avatar_url) {
                <button
                  type="button"
                  class="btn btn-ghost btn-sm remove-btn"
                  [disabled]="avatarBusy()"
                  (click)="onRemoveAvatar()"
                >
                  @if (removingAvatar()) {
                    <span class="spinner"></span>
                  }
                  Remove
                </button>
              }
            </div>
            <p class="avatar-hint">JPEG, PNG, or WebP. Max 2 MB. You can also drop an image here.</p>
          </div>

          <input
            #fileInput
            type="file"
            accept="image/jpeg,image/png,image/webp"
            class="sr-only"
            (change)="onFileSelected($event)"
          />
        </div>

        @if (user(); as u) {
          <dl class="profile-list">
            <div>
              <dt>Full name</dt>
              <dd>{{ u.full_name }}</dd>
            </div>
            <div>
              <dt>Email address</dt>
              <dd>{{ u.email }}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>
                <span class="badge badge-status-done">
                  {{ u.is_active ? 'Active' : 'Inactive' }}
                </span>
              </dd>
            </div>
            <div>
              <dt>Member since</dt>
              <dd>{{ u.created_at | date: 'longDate' }}</dd>
            </div>
          </dl>
        }
      </section>

      <section class="card panel">
        <h2>Change Password</h2>

        @if (errorMessage()) {
          <div class="alert alert-error" role="alert">{{ errorMessage() }}</div>
        }
        @if (successMessage()) {
          <div class="alert alert-success" role="status">{{ successMessage() }}</div>
        }

        <form [formGroup]="form" (ngSubmit)="onSubmit()" class="pw-form" novalidate>
          <div class="form-field">
            <label for="current-pw" class="form-label">Current password</label>
            <input
              id="current-pw"
              type="password"
              class="input"
              formControlName="current_password"
              autocomplete="current-password"
            />
          </div>

          <div class="form-field">
            <label for="new-pw" class="form-label">New password</label>
            <input
              id="new-pw"
              type="password"
              class="input"
              formControlName="new_password"
              autocomplete="new-password"
            />
            <ul class="pw-rules">
              @for (rule of passwordChecks(); track rule.label) {
                <li [class.met]="rule.met">
                  <span class="dot"></span>
                  {{ rule.label }}
                </li>
              }
            </ul>
          </div>

          <button type="submit" class="btn btn-primary" [disabled]="saving()">
            @if (saving()) {
              <span class="spinner"></span>
              Updating...
            } @else {
              Update password
            }
          </button>
        </form>
      </section>
    </div>
  `,
  styles: `
    .page-header {
      margin-bottom: 1.35rem;

      h1 {
        margin: 0;
        font-size: 24px;
        font-weight: 700;
        letter-spacing: -0.02em;
      }

      .subtitle {
        margin: 0.2rem 0 0;
        color: var(--text-muted);
      }
    }

    .settings-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
      gap: 1rem;
      align-items: start;
    }

    .panel {
      padding: 1.35rem;
      display: flex;
      flex-direction: column;
      gap: 1rem;

      h2 {
        margin: 0;
        font-size: 16px;
        font-weight: 600;
      }
    }

    .avatar-uploader {
      display: flex;
      align-items: center;
      gap: 1rem;
      padding: 0.9rem;
      border-radius: var(--radius-md);
      border: 1px dashed var(--border-strong);
      background: var(--surface-muted);
      transition: border-color 0.15s ease, background-color 0.15s ease;

      &.dragging {
        border-color: var(--primary);
        background: var(--primary-soft);
      }
    }

    .avatar-preview {
      width: 68px;
      height: 68px;
      border-radius: 50%;
      background: var(--primary-soft);
      color: var(--primary);
      font-size: 22px;
      font-weight: 700;
      display: grid;
      place-items: center;
      flex-shrink: 0;
    }

    .avatar-preview-img {
      object-fit: cover;
      border: 2px solid #fff;
      box-shadow: var(--shadow-sm);
    }

    .avatar-controls {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      min-width: 0;
    }

    .avatar-buttons {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      align-items: center;
    }

    .remove-btn {
      color: var(--danger);

      &:hover:not(:disabled) {
        background: var(--danger-soft);
        color: var(--danger-hover);
      }
    }

    .avatar-hint {
      margin: 0;
      font-size: 11.5px;
      color: var(--text-muted);
    }

    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }

    .profile-list {
      margin: 0;
      display: flex;
      flex-direction: column;
      gap: 0.85rem;

      dt {
        font-size: 12px;
        color: var(--text-muted);
        margin-bottom: 0.15rem;
      }

      dd {
        margin: 0;
        font-weight: 500;
      }
    }

    .pw-form {
      display: flex;
      flex-direction: column;
      gap: 1rem;

      .btn {
        align-self: flex-start;
      }
    }

    .pw-rules {
      list-style: none;
      margin: 0.3rem 0 0;
      padding: 0;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.25rem 0.6rem;
      font-size: 11.5px;
      color: var(--text-muted);

      li {
        display: flex;
        align-items: center;
        gap: 0.35rem;
      }

      li.met {
        color: var(--success);
      }

      .dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: currentColor;
        flex-shrink: 0;
      }
    }

    @media (max-width: 780px) {
      .settings-grid {
        grid-template-columns: 1fr;
      }
    }
  `,
})
export class SettingsPage {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly toastService = inject(ToastService);

  protected readonly user = this.authService.currentUser;
  protected readonly avatarLoadFailed = signal(false);
  protected readonly isDragging = signal(false);
  protected readonly uploadingAvatar = signal(false);
  protected readonly removingAvatar = signal(false);
  protected readonly avatarBusy = computed(
    () => this.uploadingAvatar() || this.removingAvatar(),
  );
  protected readonly avatarError = signal<string | null>(null);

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

  protected readonly saving = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly successMessage = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    current_password: ['', [Validators.required, Validators.maxLength(72)]],
    new_password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(72)]],
  });

  private readonly newPasswordValue = toSignal(this.form.controls.new_password.valueChanges, {
    initialValue: '',
  });

  protected readonly passwordChecks = computed(() => {
    const value = this.newPasswordValue();
    return [
      { label: '8+ characters', met: value.length >= 8 },
      { label: 'Uppercase letter', met: /[A-Z]/.test(value) },
      { label: 'Lowercase letter', met: /[a-z]/.test(value) },
      { label: 'One number', met: /\d/.test(value) },
      { label: 'Special character', met: /[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?`~]/.test(value) },
    ];
  });

  constructor() {
    effect(() => {
      this.user()?.avatar_url;
      this.avatarLoadFailed.set(false);
    });
  }

  protected onDragOver(event: DragEvent): void {
    event.preventDefault();
    if (!this.avatarBusy()) {
      this.isDragging.set(true);
    }
  }

  protected onDrop(event: DragEvent): void {
    event.preventDefault();
    this.isDragging.set(false);
    if (this.avatarBusy()) return;
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      this.uploadFile(file);
    }
  }

  protected onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) {
      this.uploadFile(file);
    }
  }

  protected onRemoveAvatar(): void {
    this.removingAvatar.set(true);
    this.avatarError.set(null);

    this.authService.deleteAvatar().subscribe({
      next: () => {
        this.removingAvatar.set(false);
        this.toastService.success('Profile picture removed.');
      },
      error: (err) => {
        this.removingAvatar.set(false);
        this.avatarError.set(parseApiError(err).message);
      },
    });
  }

  private uploadFile(file: File): void {
    this.avatarError.set(null);

    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      this.avatarError.set('Please select a JPEG, PNG, or WebP image.');
      return;
    }
    if (file.size === 0) {
      this.avatarError.set('The selected file is empty.');
      return;
    }
    if (file.size > MAX_AVATAR_BYTES) {
      this.avatarError.set('Image must be 2 MB or smaller.');
      return;
    }

    this.uploadingAvatar.set(true);
    this.authService.uploadAvatar(file).subscribe({
      next: () => {
        this.uploadingAvatar.set(false);
        this.avatarLoadFailed.set(false);
        this.toastService.success('Profile picture updated!');
      },
      error: (err) => {
        this.uploadingAvatar.set(false);
        this.avatarError.set(parseApiError(err).message);
      },
    });
  }

  protected onSubmit(): void {
    const allMet = this.passwordChecks().every((rule) => rule.met);
    if (this.form.invalid || !allMet) {
      this.errorMessage.set('Please satisfy all new password requirements.');
      return;
    }

    this.saving.set(true);
    this.errorMessage.set(null);
    this.successMessage.set(null);

    this.authService.changePassword(this.form.getRawValue()).subscribe({
      next: (res) => {
        this.saving.set(false);
        this.successMessage.set(res.message);
        this.toastService.success('Password updated successfully.');
        this.form.reset();
      },
      error: (err) => {
        this.saving.set(false);
        this.errorMessage.set(parseApiError(err).message);
      },
    });
  }
}
