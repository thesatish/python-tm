import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { parseApiError } from '../../core/utils/error.utils';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, RouterLink],
  template: `
    <div class="auth-page">
      <div class="card auth-card">
        <div class="auth-brand">
          <div class="brand-mark">T</div>
          <span class="brand-name">TaskFlow</span>
        </div>

        <h1 class="auth-title">Welcome back</h1>
        <p class="auth-subtitle">Sign in to manage your tasks and stay organized.</p>

        @if (errorMessage()) {
          <div class="alert alert-error auth-alert" role="alert">{{ errorMessage() }}</div>
        }

        <form [formGroup]="form" (ngSubmit)="onSubmit()" class="auth-form" novalidate>
          <div class="form-field">
            <label for="login-email" class="form-label">Email</label>
            <input
              id="login-email"
              type="email"
              class="input"
              [class.invalid]="isInvalid('email')"
              formControlName="email"
              placeholder="you@example.com"
              autocomplete="email"
            />
            @if (isInvalid('email')) {
              <span class="field-error">Enter a valid email address.</span>
            }
          </div>

          <div class="form-field">
            <label for="login-password" class="form-label">Password</label>
            <div class="password-wrap">
              <input
                id="login-password"
                [type]="showPassword() ? 'text' : 'password'"
                class="input"
                [class.invalid]="isInvalid('password')"
                formControlName="password"
                placeholder="Enter your password"
                autocomplete="current-password"
              />
              <button
                type="button"
                class="toggle-pw"
                (click)="showPassword.set(!showPassword())"
                [attr.aria-label]="showPassword() ? 'Hide password' : 'Show password'"
              >
                {{ showPassword() ? 'Hide' : 'Show' }}
              </button>
            </div>
            @if (isInvalid('password')) {
              <span class="field-error">Password is required.</span>
            }
          </div>

          <button type="submit" class="btn btn-primary submit-btn" [disabled]="submitting()">
            @if (submitting()) {
              <span class="spinner"></span>
              Signing in...
            } @else {
              Sign in
            }
          </button>
        </form>

        <p class="auth-footer">
          Don&apos;t have an account? <a routerLink="/signup">Create one</a>
        </p>
      </div>
    </div>
  `,
  styles: `
    .auth-title {
      margin: 0;
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .auth-subtitle {
      margin: 0.35rem 0 1.4rem;
      color: var(--text-muted);
    }

    .auth-alert {
      margin-bottom: 1rem;
    }

    .auth-form {
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }

    .password-wrap {
      position: relative;
      display: flex;
      align-items: center;

      .input {
        padding-right: 3.7rem;
      }
    }

    .toggle-pw {
      position: absolute;
      right: 0.55rem;
      background: transparent;
      border: none;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      padding: 0.2rem 0.35rem;

      &:hover {
        color: var(--text);
      }
    }

    .submit-btn {
      width: 100%;
      margin-top: 0.25rem;
      height: 40px;
    }

    .auth-footer {
      margin: 1.35rem 0 0;
      text-align: center;
      font-size: 13px;
      color: var(--text-secondary);
    }
  `,
})
export class LoginPage {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly toastService = inject(ToastService);
  private readonly router = inject(Router);

  protected readonly showPassword = signal(false);
  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
    password: ['', [Validators.required, Validators.maxLength(72)]],
  });

  protected isInvalid(controlName: 'email' | 'password'): boolean {
    const control = this.form.controls[controlName];
    return control.invalid && (control.touched || control.dirty);
  }

  protected onSubmit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.submitting.set(true);
    this.errorMessage.set(null);

    const { email, password } = this.form.getRawValue();
    this.authService.login({ email: email.trim(), password }).subscribe({
      next: (res) => {
        this.toastService.success(`Welcome back, ${res.user.full_name}!`);
        void this.router.navigate(['/tasks']);
      },
      error: (err) => {
        this.submitting.set(false);
        this.errorMessage.set(parseApiError(err).message);
      },
    });
  }
}
