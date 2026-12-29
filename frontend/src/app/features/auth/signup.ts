import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { parseApiError } from '../../core/utils/error.utils';

@Component({
  selector: 'app-signup',
  imports: [ReactiveFormsModule, RouterLink],
  template: `
    <div class="auth-page">
      <div class="card auth-card">
        <div class="auth-brand">
          <div class="brand-mark">T</div>
          <span class="brand-name">TaskFlow</span>
        </div>

        <h1 class="auth-title">Create your account</h1>
        <p class="auth-subtitle">Start organizing tasks with secure JWT authentication.</p>

        @if (errorMessage()) {
          <div class="alert alert-error auth-alert" role="alert">{{ errorMessage() }}</div>
        }

        <form [formGroup]="form" (ngSubmit)="onSubmit()" class="auth-form" novalidate>
          <div class="form-field">
            <label for="signup-name" class="form-label">Full name</label>
            <input
              id="signup-name"
              type="text"
              class="input"
              [class.invalid]="isInvalid('full_name')"
              formControlName="full_name"
              placeholder="Aarav Sharma"
              autocomplete="name"
            />
            @if (isInvalid('full_name')) {
              <span class="field-error">Full name must be 2–100 characters.</span>
            }
          </div>

          <div class="form-field">
            <label for="signup-email" class="form-label">Email</label>
            <input
              id="signup-email"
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
            <label for="signup-password" class="form-label">Password</label>
            <div class="password-wrap">
              <input
                id="signup-password"
                [type]="showPassword() ? 'text' : 'password'"
                class="input"
                [class.invalid]="isInvalid('password') || (submitted() && !allPasswordRulesMet())"
                formControlName="password"
                placeholder="Create a strong password"
                autocomplete="new-password"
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

            <ul class="pw-rules" aria-label="Password requirements">
              @for (rule of passwordChecks(); track rule.label) {
                <li [class.met]="rule.met">
                  <span class="dot"></span>
                  {{ rule.label }}
                </li>
              }
            </ul>
          </div>

          <button type="submit" class="btn btn-primary submit-btn" [disabled]="submitting()">
            @if (submitting()) {
              <span class="spinner"></span>
              Creating account...
            } @else {
              Create account
            }
          </button>
        </form>

        <p class="auth-footer">
          Already have an account? <a routerLink="/login">Sign in</a>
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
export class SignupPage {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly toastService = inject(ToastService);
  private readonly router = inject(Router);

  protected readonly showPassword = signal(false);
  protected readonly submitting = signal(false);
  protected readonly submitted = signal(false);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(100)]],
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
    password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(72)]],
  });

  private readonly passwordValue = toSignal(this.form.controls.password.valueChanges, {
    initialValue: '',
  });

  protected readonly passwordChecks = computed(() => {
    const value = this.passwordValue();
    return [
      { label: '8+ characters', met: value.length >= 8 },
      { label: 'Uppercase letter', met: /[A-Z]/.test(value) },
      { label: 'Lowercase letter', met: /[a-z]/.test(value) },
      { label: 'One number', met: /\d/.test(value) },
      { label: 'Special character', met: /[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?`~]/.test(value) },
    ];
  });

  protected readonly allPasswordRulesMet = computed(() =>
    this.passwordChecks().every((check) => check.met),
  );

  protected isInvalid(controlName: 'full_name' | 'email' | 'password'): boolean {
    const control = this.form.controls[controlName];
    return control.invalid && (control.touched || control.dirty);
  }

  protected onSubmit(): void {
    this.submitted.set(true);
    if (this.form.invalid || !this.allPasswordRulesMet()) {
      this.form.markAllAsTouched();
      return;
    }

    this.submitting.set(true);
    this.errorMessage.set(null);

    const { full_name, email, password } = this.form.getRawValue();
    this.authService
      .signup({
        full_name: full_name.trim(),
        email: email.trim(),
        password,
      })
      .subscribe({
        next: (res) => {
          this.toastService.success(`Account created! Welcome, ${res.user.full_name}.`);
          void this.router.navigate(['/tasks']);
        },
        error: (err) => {
          this.submitting.set(false);
          this.errorMessage.set(parseApiError(err).message);
        },
      });
  }
}
