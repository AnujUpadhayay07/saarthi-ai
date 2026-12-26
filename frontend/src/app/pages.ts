import { Component, inject, ChangeDetectorRef } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { timeout } from 'rxjs';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { API_BASE_URL } from './api';

@Component({
  standalone: true,
  imports: [RouterLink],
  template: `
  <section class="hero">
    <div class="hero-copy">
      <span class="eyebrow"><span class="eyebrow-dot"></span> A better way to learn</span>
      <h1>Curiosity deserves<br>better answers.</h1>
      <p class="hero-description">A personal learning companion that helps you understand ideas, ask questions and build knowledge &#8212; one conversation at a time.</p>
      <div class="hero-actions">
        <a routerLink="/signup" class="button">Start learning <span aria-hidden="true">&#8594;</span></a>
        <a href="#how-it-works" class="text-link">See how it works</a>
      </div>
      <p class="hero-note">Learn at your own pace. In your own language.</p>
    </div>
    <div class="hero-visual">
      <div class="learning-card">
        <div class="learning-card-top"><span class="card-label">YOUR LEARNING SPACE</span><span class="status-dot">Ready to learn</span></div>
        <div class="card-question">
          <span class="question-icon">?</span>
          <div><span class="card-label">TRY ASKING</span><p>Why does the sky appear blue?</p></div>
        </div>
        <div class="card-answer">
          <div class="answer-brand"><span class="mini-mark">S</span> Saarthi AI <span class="answer-tag">EXPLANATION</span></div>
          <p>Sunlight contains many colours. As it travels through our atmosphere, blue light scatters more than most other colours &#8212; which is why we see a blue sky.</p>
          <div class="answer-footer"><span>Simple explanations</span><span>Made for learning</span></div>
        </div>
        <div class="card-bottom"><span class="tiny-avatar">&#10022;</span><span>Every question is a place to start.</span></div>
      </div>
      <div class="visual-caption">Understand more. Memorise less.</div>
    </div>
  </section>

  <section id="features" class="section-block">
    <div class="section-heading"><span class="eyebrow">BUILT AROUND YOU</span><h2>Learning should feel natural.</h2><p>Useful tools that make it easier to explore a subject and understand it deeply.</p></div>
    <div class="feature-grid">
      <article class="feature-card"><span class="feature-number">01</span><div class="feature-icon">&#9998;</div><h3>Ask without hesitation</h3><p>Bring your questions, big or small. Explore a topic through a conversation that moves at your pace.</p></article>
      <article class="feature-card"><span class="feature-number">02</span><div class="feature-icon">&#9673;</div><h3>Learn by listening</h3><p>Use voice-based learning to make explanations easier to follow and more accessible.</p></article>
      <article class="feature-card"><span class="feature-number">03</span><div class="feature-icon">&#10003;</div><h3>Practise what you learn</h3><p>Test your understanding with practice questions and clear explanations of your answers.</p></article>
    </div>
  </section>

  <section id="how-it-works" class="section-block how-section">
    <div class="section-heading"><span class="eyebrow">A SIMPLE PROCESS</span><h2>From question to understanding.</h2></div>
    <div class="steps-grid">
      <div class="step"><span>01</span><h3>Choose a topic</h3><p>Start with something you want to understand.</p></div>
      <div class="step"><span>02</span><h3>Have a conversation</h3><p>Ask questions and get explanations in your preferred language.</p></div>
      <div class="step"><span>03</span><h3>Put it into practice</h3><p>Check your understanding and keep learning.</p></div>
    </div>
  </section>

  <section id="languages" class="language-section">
    <div><span class="eyebrow">MADE FOR MORE VOICES</span><h2>Learn in the language<br>that feels right.</h2><p>Saarthi AI is being built with multilingual learning in mind, including support for Indian languages through Sarvam AI.</p></div>
    <div class="language-list"><span>English</span><span>&#2361;&#2367;&#2344;&#2381;&#2342;&#2368;</span><span>&#2476;&#2494;&#2434;&#2482;&#2494;</span><span>&#2980;&#2990;&#3007;&#2996;&#3021;</span><span>&#3108;&#3142;&#3122;&#3137;&#3095;&#3137;</span><span>&#2350;&#2352;&#2366;&#2336;&#2368;</span></div>
  </section>

  <section class="closing-cta"><div><span class="eyebrow">YOUR NEXT QUESTION STARTS HERE</span><h2>Make room for curiosity.</h2><p>Start exploring ideas with Saarthi AI.</p></div><a routerLink="/signup" class="button button-light">Create your account <span>&#8594;</span></a></section>
  `
})
export class LandingPage {}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  template: `
  <section class="auth-shell">
    <div class="auth-left">
      

            <a routerLink="/" class="auth-brand" aria-label="Saarthi AI home">
        <span class="brand-mark"><span class="brand-letter">S</span></span>
        <span>Saarthi<span class="brand-ai"> AI</span></span>
      </a>
<div class="auth-form-panel">
        <a routerLink="/" class="auth-back">&#8592; Back to home</a>
        <span class="auth-kicker">WELCOME BACK</span>
        <h1>Welcome back</h1>
        <p class="auth-subtitle">Sign in to continue your learning journey.</p>

        <form (ngSubmit)="submit()" #form="ngForm" autocomplete="off">
          <label for="login-email">Email address</label>
          <input id="login-email" type="email" name="email" autocomplete="off" [(ngModel)]="email"
            required email placeholder="you@example.com">

          <div class="password-label">
            <label for="login-password">Password</label>
            <a routerLink="/forgot-password">Forgot password?</a>
          </div>
          <input id="login-password" type="password" name="password" autocomplete="new-password"
            [(ngModel)]="password" required minlength="8"
            placeholder="Enter your password">

          <button class="auth-submit" type="submit"
            [disabled]="!form.valid || loading">
            @if (loading) {
              <span class="button-spinner" aria-hidden="true"></span>
              Signing in...
            } @else {
              Sign in
            }
          </button>
        </form>

        <div class="auth-divider"><span>OR</span></div>
        <button class="oauth-button" type="button" (click)="githubNotice()">
          <svg class="github-mark" viewBox="0 0 24 24" aria-hidden="true">
  <path fill="currentColor" d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.56.1.76-.24.76-.54v-2.1c-3.1.67-3.76-1.31-3.76-1.31-.5-1.28-1.24-1.62-1.24-1.62-1.01-.69.08-.68.08-.68 1.12.08 1.71 1.15 1.71 1.15.99 1.7 2.6 1.21 3.23.93.1-.72.39-1.21.7-1.49-2.47-.28-5.07-1.24-5.07-5.5 0-1.22.44-2.21 1.15-2.99-.12-.28-.5-1.42.11-2.95 0 0 .94-.3 3.05 1.14a10.6 10.6 0 0 1 5.55 0c2.11-1.44 3.05-1.14 3.05-1.14.61 1.53.23 2.67.11 2.95.72.78 1.15 1.77 1.15 2.99 0 4.27-2.6 5.21-5.08 5.49.4.35.75 1.02.75 2.06v3.07c0 .3.2.65.77.54A11.1 11.1 0 0 0 12 .9Z"/>
</svg> Continue with GitHub
        </button>

        @if (notice) {
          <p class="form-notice" role="status">{{notice}}</p>
        }

        <p class="auth-switch">
          Don't have an account? <a routerLink="/signup">Create account</a>
        </p>
        <p class="auth-legal">
          By continuing, you agree to our
          <a routerLink="/terms">Terms</a> and
          <a routerLink="/privacy-policy">Privacy Policy</a>.
        </p>
      </div>
    </div>

    <aside class="auth-promo">
      <div class="auth-promo-copy">
        <span class="promo-kicker">YOUR SPACE. YOUR PACE.</span>
        <h2>Back to<br>what's next.</h2>
        <p>Every question is a new opportunity to learn something.</p>
      </div>
      <span class="promo-decoration promo-circle"></span>
      <span class="promo-decoration promo-orbit"></span>
    </aside>
  </section>
  `
})
export class LoginPage {
  private http = inject(HttpClient);
  private router = inject(Router);
  private cdr = inject(ChangeDetectorRef);

  email = '';
  password = '';
  loading = false;
  notice = '';

  constructor() {
    if (this.route.snapshot.queryParamMap.has('oauth_error')) {
      this.notice = 'GitHub sign-in could not be completed. Please try again.';
      this.router.navigate([], { queryParams: {}, replaceUrl: true });
    }
  }

  private route = inject(ActivatedRoute);

  submit(): void {
    if (this.loading) return;

    const email = this.email.trim().toLowerCase();
    if (!email || !this.password) {
      this.notice = 'Please enter your email and password.';
      return;
    }

    this.loading = true;
    this.notice = '';
    this.cdr.markForCheck();

    this.http.post<{
      access_token: string;
      user: { id: number; name: string; email: string };
    }>(`${API_BASE_URL}/api/auth/login`, {
      email,
      password: this.password
    }).pipe(timeout({ first: 15000 })).subscribe({
      next: result => {
        sessionStorage.setItem('saarthi_access_token', result.access_token);
        this.password = '';
        this.loading = false;
        this.cdr.markForCheck();
        this.router.navigateByUrl('/learn');
      },
      error: error => {
        this.notice = error?.name === 'TimeoutError'
          ? 'Login request timed out. Please try again.'
          : (typeof error?.error?.detail === 'string'
              ? error.error.detail
              : 'Unable to sign in. Check your connection and try again.');
        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  githubNotice(): void {
    window.location.assign(`${API_BASE_URL}/api/auth/github/start?mode=login`);
  }
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  template: `
  <section class="auth-shell">
    <div class="auth-left">
      

            <a routerLink="/" class="auth-brand" aria-label="Saarthi AI home">
        <span class="brand-mark"><span class="brand-letter">S</span></span>
        <span>Saarthi<span class="brand-ai"> AI</span></span>
      </a>
<div class="auth-form-panel signup-panel">
        <a routerLink="/" class="auth-back">&#8592; Back to home</a>
        <span class="auth-kicker">GET STARTED</span>
        <h1>Create your account</h1>
        <p class="auth-subtitle">Start learning something new today.</p>

        <form (ngSubmit)="submit()" #form="ngForm" autocomplete="off">
          <label for="signup-name">Your name</label>
          <input id="signup-name" name="name" [(ngModel)]="name"
            required minlength="2" placeholder="Your name">

          <label for="signup-email">Email address</label>
          <input id="signup-email" type="email" name="email"
            [(ngModel)]="email" required email placeholder="you@example.com">

          <label for="signup-password">Create password</label>
          <input id="signup-password" type="password" name="password"
            [(ngModel)]="password" required minlength="8" maxlength="15"
            placeholder="At least 8 characters">
          <div class="password-strength" aria-live="polite">
            <div class="strength-heading">
              <span>Password strength</span>
              <strong [class]="'strength-label ' + passwordStrength.toLowerCase().replace(' ', '-')">{{ passwordStrength }}</strong>
            </div>
            <div class="strength-track">
              <span class="weak-segment" [class.active]="strengthScore >= 1"></span>
              <span class="medium-segment" [class.active]="strengthScore >= 3"></span>
              <span class="strong-segment" [class.active]="strengthScore >= 5"></span>
            </div>
            <p class="password-limit">{{ password.length }}/15 characters</p>
            <ul class="password-rules">
              <li [class.rule-passed]="hasMinLength">{{ hasMinLength ? '✓' : '○' }} At least 8 characters</li>
              <li [class.rule-passed]="hasUppercase">{{ hasUppercase ? '✓' : '○' }} Uppercase letter (A-Z)</li>
              <li [class.rule-passed]="hasLowercase">{{ hasLowercase ? '✓' : '○' }} Lowercase letter (a-z)</li>
              <li [class.rule-passed]="hasNumber">{{ hasNumber ? '✓' : '○' }} Number (0-9)</li>
              <li [class.rule-passed]="hasSpecial">{{ hasSpecial ? '✓' : '○' }} Special character</li>
              <li [class.rule-passed]="hasStrongLength">{{ hasStrongLength ? '✓' : '○' }} 12+ characters for Strong</li>
            </ul>
          </div>

          <button class="auth-submit" type="submit"
            [disabled]="!form.valid || !isPasswordValid || loading">
            @if (loading) {
              <span class="button-spinner" aria-hidden="true"></span>
              Creating account...
            } @else {
              Create account
            }
          </button>
        </form>

        <div class="auth-divider"><span>OR</span></div>
        <button class="oauth-button" type="button" (click)="githubNotice()">
          <svg class="github-mark" viewBox="0 0 24 24" aria-hidden="true">
  <path fill="currentColor" d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.56.1.76-.24.76-.54v-2.1c-3.1.67-3.76-1.31-3.76-1.31-.5-1.28-1.24-1.62-1.24-1.62-1.01-.69.08-.68.08-.68 1.12.08 1.71 1.15 1.71 1.15.99 1.7 2.6 1.21 3.23.93.1-.72.39-1.21.7-1.49-2.47-.28-5.07-1.24-5.07-5.5 0-1.22.44-2.21 1.15-2.99-.12-.28-.5-1.42.11-2.95 0 0 .94-.3 3.05 1.14a10.6 10.6 0 0 1 5.55 0c2.11-1.44 3.05-1.14 3.05-1.14.61 1.53.23 2.67.11 2.95.72.78 1.15 1.77 1.15 2.99 0 4.27-2.6 5.21-5.08 5.49.4.35.75 1.02.75 2.06v3.07c0 .3.2.65.77.54A11.1 11.1 0 0 0 12 .9Z"/>
</svg> Sign up with GitHub
        </button>

        @if (notice) {
          <p class="form-notice" role="status">{{notice}}</p>
        }

        <p class="auth-switch">
          Already have an account? <a routerLink="/login">Log in</a>
        </p>
        <p class="auth-legal">
          By creating an account, you agree to our
          <a routerLink="/terms">Terms</a> and
          <a routerLink="/privacy-policy">Privacy Policy</a>.
        </p>
      </div>
    </div>

    <aside class="auth-promo">
      <div class="auth-promo-copy">
        <span class="promo-kicker">A NEW CHAPTER STARTS HERE.</span>
        <h2>Learn more.<br>Become more.</h2>
        <p>Small steps, fresh ideas and a better way to learn&#8212;at your own pace.</p>
      </div>
      <span class="promo-decoration promo-circle"></span>
      <span class="promo-decoration promo-orbit"></span>
    </aside>
  </section>
  `
})
export class SignupPage {
  private http = inject(HttpClient);
  private cdr = inject(ChangeDetectorRef);

  name = '';
  email = '';
  password = '';
  loading = false;
  notice = '';

  get hasMinLength(): boolean { return this.password.length >= 8; }
  get hasUppercase(): boolean { return /[A-Z]/.test(this.password); }
  get hasLowercase(): boolean { return /[a-z]/.test(this.password); }
  get hasNumber(): boolean { return /[0-9]/.test(this.password); }
  get hasSpecial(): boolean { return /[^A-Za-z0-9]/.test(this.password); }
  get hasStrongLength(): boolean { return this.password.length >= 12; }

  get strengthScore(): number {
    return [this.hasMinLength, this.hasUppercase, this.hasLowercase,
      this.hasNumber, this.hasSpecial].filter(Boolean).length;
  }

  get isPasswordValid(): boolean {
    return this.password.length <= 15 && this.hasMinLength &&
      this.hasUppercase && this.hasLowercase &&
      this.hasNumber && this.hasSpecial;
  }

  get passwordStrength(): string {
    if (!this.password) return 'Not set';
    if (this.strengthScore <= 2) return 'Weak';
    if (this.strengthScore <= 4 || !this.hasStrongLength) return 'Medium';
    return 'Strong';
  }
  submit(): void {
    if (this.loading) return;

    const name = this.name.trim();
    const email = this.email.trim().toLowerCase();

    if (name.length < 2) {
      this.notice = 'Please enter your name.';
      return;
    }

    if (!email || !email.includes('@')) {
      this.notice = 'Please enter a valid email address.';
      return;
    }

    if (this.password.length < 8) {
      this.notice = 'Password must contain at least 8 characters.';
      return;
    }

    if (!this.isPasswordValid) {
      this.notice = 'Password must meet all required rules.';
      return;
    }

    this.loading = true;
    this.notice = '';
    this.cdr.markForCheck();

    this.http.post<{
      message: string;
      user: { id: number; name: string; email: string };
    }>(`${API_BASE_URL}/api/auth/register`, {
      name,
      email,
      password: this.password
    }).pipe(
      timeout({ first: 15000 })
    ).subscribe({
      next: result => {
        this.notice = `Account created successfully for ${result.user.email}. Your details are saved.`;
        this.password = '';
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: error => {
        if (error?.name === 'TimeoutError') {
          this.notice = 'The request timed out. Check your connection and verify whether the account was created before retrying.';
        } else {
          const detail = error?.error?.detail;
          this.notice = typeof detail === 'string'
            ? detail
            : 'Unable to create your account. Please try again.';
        }

        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  githubNotice(): void {
    window.location.assign(`${API_BASE_URL}/api/auth/github/start?mode=register`);
  }
}

@Component({
  standalone: true,
  imports: [RouterLink],
  template: `
  <section class="auth-wrap">
    <div class="auth-card">
      <span class="auth-kicker">GITHUB SIGN-IN</span>
      <h1>{{title}}</h1>
      <p class="auth-subtitle" role="status">{{message}}</p>
      @if (failed) {
        <a routerLink="/login" class="button auth-submit">Back to login</a>
      }
    </div>
  </section>
  `
})
export class GithubCallbackPage {
  private route = inject(ActivatedRoute);
  private http = inject(HttpClient);
  private router = inject(Router);
  private cdr = inject(ChangeDetectorRef);

  title = 'Completing sign-in';
  message = 'Verifying your GitHub account securely...';
  failed = false;

  constructor() {
    const error = this.route.snapshot.queryParamMap.get('oauth_error');
    const code = this.route.snapshot.queryParamMap.get('code');

    if (error || !code) {
      this.showError('GitHub sign-in was cancelled or could not be verified. Please try again.');
      this.router.navigate([], { queryParams: {}, replaceUrl: true });
      return;
    }

    this.http.post<{
      access_token: string;
      user: { id: number; name: string; email: string };
    }>(`${API_BASE_URL}/api/auth/github/exchange`, { code })
      .pipe(timeout({ first: 15000 }))
      .subscribe({
        next: result => {
          sessionStorage.setItem('saarthi_access_token', result.access_token);
          this.router.navigateByUrl('/learn', { replaceUrl: true });
        },
        error: () => {
          this.showError('This sign-in link expired or was already used. Please start again.');
          this.router.navigate([], { queryParams: {}, replaceUrl: true });
        }
      });
  }

  private showError(message: string): void {
    this.title = 'Sign-in unsuccessful';
    this.message = message;
    this.failed = true;
    this.cdr.markForCheck();
  }
}


@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  template: `
  <section class="auth-wrap">
    <div class="auth-card">
      <a routerLink="/login" class="back-link">&#8592; Back to login</a>

      @if (stage === 'email') {
        <span class="auth-kicker">ACCOUNT RECOVERY</span>
        <h1>Forgot your password?</h1>
        <p class="auth-subtitle">Enter your registered email. We'll send you a verification code.</p>
        <form (ngSubmit)="sendOtp()" #emailForm="ngForm" autocomplete="off">
          <label for="recovery-email">Email address</label>
          <input id="recovery-email" type="email" name="email"
            [(ngModel)]="email" required email placeholder="you@example.com">
          <button class="button auth-submit" type="submit"
            [disabled]="!emailForm.valid || loading">
            @if (loading) { <span class="button-spinner"></span> Sending... }
            @else { Send OTP }
          </button>
        </form>
      }

      @if (stage === 'otp') {
        <span class="auth-kicker">EMAIL VERIFICATION</span>
        <h1>Check your inbox</h1>
        <p class="auth-subtitle">Enter the six-digit code sent to {{email}}. It expires in 10 minutes.</p>
        <form (ngSubmit)="verifyOtp()" #otpForm="ngForm">
          <label for="recovery-otp">6-digit OTP</label>
          <input id="recovery-otp" type="text" name="otp"
            [(ngModel)]="otp" required pattern="[0-9]{6}" minlength="6" maxlength="6"
            inputmode="numeric" autocomplete="one-time-code" placeholder="Enter OTP">
          <button class="button auth-submit" type="submit"
            [disabled]="!otpForm.valid || loading">
            @if (loading) { <span class="button-spinner"></span> Verifying... }
            @else { Verify OTP }
          </button>
        </form>
        <button class="recovery-text-button" type="button"
          [disabled]="loading || resendWait > 0" (click)="sendOtp()">
          {{resendWait > 0 ? 'Resend available in ' + resendWait + 's' : 'Resend code'}}
        </button>
        <button class="recovery-text-button" type="button"
          [disabled]="loading" (click)="stage = 'email'; notice = ''">Change email</button>
      }

      @if (stage === 'password') {
        <span class="auth-kicker">NEW PASSWORD</span>
        <h1>Create a new password</h1>
        <p class="auth-subtitle">Choose a new password for your Saarthi AI account.</p>
        <form (ngSubmit)="completeReset()" #passwordForm="ngForm">
          <label for="new-password">New password</label>
          <input id="new-password" type="password" name="newPassword"
            [(ngModel)]="newPassword" required minlength="8" maxlength="15"
            autocomplete="new-password" placeholder="8?15 characters">
          <label for="confirm-password">Confirm password</label>
          <input id="confirm-password" type="password" name="confirmPassword"
            [(ngModel)]="confirmPassword" required minlength="8" maxlength="15"
            autocomplete="new-password" placeholder="Re-enter password">
          <p class="recovery-hint">Use uppercase, lowercase, a number and a special character.</p>
          <button class="button auth-submit" type="submit"
            [disabled]="!passwordForm.valid || loading || newPassword !== confirmPassword">
            @if (loading) { <span class="button-spinner"></span> Updating... }
            @else { Reset password }
          </button>
        </form>
      }

      @if (stage === 'done') {
        <span class="auth-kicker">PASSWORD UPDATED</span>
        <h1>You're all set.</h1>
        <p class="auth-subtitle">Your password has been changed. You can now sign in with your new password.</p>
        <a routerLink="/login" class="button auth-submit recovery-login-link">Go to login</a>
      }

      @if (notice) {
        <p class="form-notice" role="status">{{notice}}</p>
      }
    </div>
  </section>
  `
})
export class ForgotPasswordPage {
  private http = inject(HttpClient);
  private cdr = inject(ChangeDetectorRef);

  email = '';
  otp = '';
  resetToken = '';
  newPassword = '';
  confirmPassword = '';
  stage: 'email' | 'otp' | 'password' | 'done' = 'email';
  loading = false;
  notice = '';
  resendWait = 0;
  private resendTimer?: ReturnType<typeof setInterval>;

  private startResendCooldown(seconds = 60): void {
    if (this.resendTimer) clearInterval(this.resendTimer);
    this.resendWait = seconds;
    this.resendTimer = setInterval(() => {
      this.resendWait = Math.max(0, this.resendWait - 1);
      if (!this.resendWait && this.resendTimer) clearInterval(this.resendTimer);
      this.cdr.markForCheck();
    }, 1000);
  }

  private getRecoveryErrorMessage(error: any, fallback: string): string {
    const detail = error?.error?.detail;

    if (typeof detail === 'string') return detail;

    if (Array.isArray(detail)) {
      return detail.map(item =>
        typeof item === 'string' ? item : (item?.msg || item?.message || JSON.stringify(item))
      ).join(' | ');
    }

    if (detail && typeof detail === 'object') {
      return detail.message || detail.msg || JSON.stringify(detail);
    }

    const message = error?.error?.message;
    return typeof message === 'string' ? message : fallback;
  }

  sendOtp(): void {
    if (this.loading || !this.email.trim()) return;
    this.loading = true;
    this.notice = '';

    this.http.post<{message: string}>(
      `${API_BASE_URL}/api/auth/password-reset/request`,
      {email: this.email.trim().toLowerCase()}
    ).pipe(timeout({first: 20000})).subscribe({
      next: result => {
        this.stage = 'otp';
        this.notice = result.message;
        this.otp = '';
        this.startResendCooldown();
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: error => {
        this.notice = this.getRecoveryErrorMessage(error, 'Could not send the email. Check your connection and email configuration.');
        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  verifyOtp(): void {
    if (this.loading || !/^\d{6}$/.test(this.otp)) return;
    this.loading = true;
    this.notice = '';

    this.http.post<{reset_token: string}>(
      `${API_BASE_URL}/api/auth/password-reset/verify`,
      {email: this.email.trim().toLowerCase(), otp: this.otp}
    ).pipe(timeout({first: 15000})).subscribe({
      next: result => {
        this.resetToken = result.reset_token;
        this.stage = 'password';
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: error => {
        this.notice = this.getRecoveryErrorMessage(error, 'OTP verification failed. Please try again.');
        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }

  completeReset(): void {
    if (this.loading || this.newPassword !== this.confirmPassword) return;
    if (
      this.newPassword.length < 8 || this.newPassword.length > 15 ||
      !/[A-Z]/.test(this.newPassword) || !/[a-z]/.test(this.newPassword) ||
      !/[0-9]/.test(this.newPassword) || !/[^A-Za-z0-9]/.test(this.newPassword)
    ) {
      this.notice = 'Password must be 8?15 characters and include uppercase, lowercase, number and special character.';
      return;
    }

    this.loading = true;
    this.notice = '';

    this.http.post<{message: string}>(
      `${API_BASE_URL}/api/auth/password-reset/complete`,
      {
        email: this.email.trim().toLowerCase(),
        reset_token: this.resetToken,
        new_password: this.newPassword
      }
    ).pipe(timeout({first: 15000})).subscribe({
      next: result => {
        sessionStorage.removeItem('saarthi_access_token');
        this.stage = 'done';
        this.notice = result.message;
        this.otp = '';
        this.resetToken = '';
        this.newPassword = '';
        this.confirmPassword = '';
        this.loading = false;
        this.cdr.markForCheck();
      },
      error: error => {
        this.notice = this.getRecoveryErrorMessage(error, 'Password reset failed. Please verify your code again.');
        this.loading = false;
        this.cdr.markForCheck();
      }
    });
  }
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  styles: [`
    .daily-goal { margin: 28px 0 48px; padding: 24px; border: 1px solid var(--border); border-radius: 12px; background: var(--surface); }
    .goal-top { display:flex; align-items:flex-start; justify-content:space-between; gap:18px; flex-wrap:wrap; }
    .goal-top h2 { margin:8px 0 5px; font-size:23px; }
    .goal-top p { margin:0; font-size:13px; }
    .goal-select { display:grid; gap:5px; color:var(--muted); font-size:11px; font-weight:700; }
    .goal-select select { min-width:118px; padding:9px 11px; border:1px solid var(--border); border-radius:8px; background:var(--bg); color:var(--text); }
    .goal-progress { height:9px; margin:22px 0 10px; overflow:hidden; border-radius:20px; background:var(--surface-soft); }
    .goal-progress span { display:block; height:100%; border-radius:inherit; background:var(--brand); transition:width .2s ease; }
    .goal-meta { display:flex; justify-content:space-between; gap:12px; color:var(--muted); font-size:12px; }
    .goal-actions { display:flex; align-items:center; justify-content:space-between; gap:14px; flex-wrap:wrap; margin-top:19px; }
    .goal-actions small { color:var(--muted); font-size:11px; }
    .goal-actions button { min-height:39px; padding:0 14px; border:1px solid var(--brand); border-radius:8px; background:var(--brand); color:#fff; font-weight:700; cursor:pointer; }
    .goal-actions button:disabled { opacity:.5; cursor:default; }
    @media(max-width:600px) { .daily-goal { padding:18px; } .goal-meta { font-size:11px; } }
  `],
  template: `
  <section class="app-page">
    <div class="page-heading"><span class="eyebrow">YOUR LEARNING SPACE</span><h1>Good to see you.</h1><p>What would you like to understand today?</p></div>
    <a routerLink="/tutor" class="dashboard-prompt"><span class="prompt-symbol">&#9998;</span><span><strong>Ask Saarthi AI</strong><small>Start with a question, a concept or a topic.</small></span><span class="prompt-arrow">&#8594;</span></a>
    <section class="daily-goal" aria-labelledby="daily-goal-title">
      <div class="goal-top">
        <div><span class="eyebrow">BUILD A LEARNING HABIT</span><h2 id="daily-goal-title">Your daily learning goal</h2><p>A small, consistent session adds up over time.</p></div>
        <label class="goal-select">Daily target
          <select [ngModel]="goalMinutes" (ngModelChange)="setGoal($event)" aria-label="Daily learning target">
            <option [ngValue]="15">15 minutes</option><option [ngValue]="30">30 minutes</option><option [ngValue]="45">45 minutes</option><option [ngValue]="60">60 minutes</option>
          </select>
        </label>
      </div>
      <div class="goal-progress" role="progressbar" [attr.aria-valuenow]="completedMinutes" [attr.aria-valuemin]="0" [attr.aria-valuemax]="goalMinutes" [attr.aria-label]="completedMinutes + ' of ' + goalMinutes + ' learning minutes completed'">
        <span [style.width.%]="progressPercent"></span>
      </div>
      <div class="goal-meta"><strong>{{completedMinutes}} / {{goalMinutes}} min completed</strong><span>{{remainingMinutes === 0 ? 'Daily goal reached' : remainingMinutes + ' min to go'}}</span></div>
      <div class="goal-actions"><small>Progress is saved on this device. Log a session after you finish learning.</small><button type="button" (click)="logSession()" [disabled]="remainingMinutes === 0">+ Log 15-minute session</button></div>
    </section>
    <div class="section-heading dashboard-heading"><span class="eyebrow">EXPLORE</span><h2>Pick a place to begin.</h2></div>
    <div class="topic-grid">
      <a routerLink="/tutor" class="topic-card"><span>01</span><h3>Science</h3><p>Explore how the world works.</p></a>
      <a routerLink="/tutor" class="topic-card"><span>02</span><h3>Technology</h3><p>Understand tools and ideas shaping tomorrow.</p></a>
      <a routerLink="/tutor" class="topic-card"><span>03</span><h3>General knowledge</h3><p>Build a wider view of the world.</p></a>
      <a routerLink="/tutor" class="topic-card"><span>04</span><h3>Mathematics</h3><p>Work through problems step by step.</p></a>
    </div>
  </section>
  `
})
export class DashboardPage {
  goalMinutes = 30;
  completedMinutes = 0;
  private readonly storageKey = 'saarthi-daily-learning';
  private readonly legacyStorageKey = 'seekho-daily-learning';

  constructor() {
    const today = new Date().toLocaleDateString('en-CA');
    try {
      const storedProgress = localStorage.getItem(this.storageKey) ?? localStorage.getItem(this.legacyStorageKey);
      const saved = JSON.parse(storedProgress || 'null');
      if (saved?.date === today) {
        this.goalMinutes = [15, 30, 45, 60].includes(saved.goal) ? saved.goal : 30;
        this.completedMinutes = Math.max(0, Math.min(this.goalMinutes, Number(saved.completed) || 0));
      } else {
        this.saveProgress(today);
      }
    } catch {
      this.saveProgress(today);
    }
  }

  get progressPercent(): number {
    return Math.min(100, Math.round((this.completedMinutes / this.goalMinutes) * 100));
  }

  get remainingMinutes(): number {
    return Math.max(0, this.goalMinutes - this.completedMinutes);
  }

  setGoal(value: number): void {
    this.goalMinutes = Number(value);
    this.completedMinutes = Math.min(this.completedMinutes, this.goalMinutes);
    this.saveProgress();
  }

  logSession(): void {
    this.completedMinutes = Math.min(this.goalMinutes, this.completedMinutes + 15);
    this.saveProgress();
  }

  private saveProgress(date = new Date().toLocaleDateString('en-CA')): void {
    localStorage.setItem(this.storageKey, JSON.stringify({
      date, goal: this.goalMinutes, completed: this.completedMinutes
    }));
  }
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  template: `
  <section class="tutor-page">
    <div class="tutor-heading"><a routerLink="/learn" class="back-link">&#8592; Dashboard</a><span class="eyebrow">YOUR PERSONAL LEARNING COMPANION</span><h1>What are you curious about?</h1><p>Ask a question and explore it in a way that makes sense to you.</p></div>
    <div class="chat-panel">
      <div class="chat-top"><span class="online-dot"></span><strong>Saarthi AI Tutor</strong><span class="chat-mode">Text learning</span></div>
      <div class="chat-body">
        <div class="assistant-message"><span class="assistant-avatar">s</span><div><strong>Saarthi AI</strong><p>Hello! I'm here to help you understand new ideas. What would you like to learn today?</p></div></div>
        @if (answer) {
          <div class="user-message"><span>{{ lastQuestion }}</span></div>
          <div class="assistant-message"><span class="assistant-avatar">s</span><div><strong>Saarthi AI</strong><p class="answer-text">{{answer}}</p><small class="mode-label">{{mode === 'sarvam' ? 'Powered by Sarvam AI' : 'Development preview'}}</small></div></div>
        }
        @if (error) { <p class="error-message" role="alert">{{error}}</p> }
        @if (loading) { <div class="loading-row"><span class="spinner"></span> Thinking through your question&#8230;</div> }
      </div>
      <form class="chat-input-area" (ngSubmit)="send()">
        <label class="visually-hidden" for="tutor-question">Your question</label>
        <textarea id="tutor-question" name="question" [(ngModel)]="question" rows="2" maxlength="2000" placeholder="Ask anything you want to understand&#8230;" (keydown.enter)="onEnter($event)"></textarea>
        <div class="chat-controls"><label for="tutor-language">Answer in</label><select id="tutor-language" name="language" [(ngModel)]="language"><option>English</option><option>Hindi</option><option>Bengali</option><option>Tamil</option><option>Telugu</option><option>Marathi</option></select><span class="character-count">{{question.length}}/2000</span><button class="button send-button" type="submit" [disabled]="loading || question.trim().length < 2">{{loading ? 'Thinking&#8230;' : 'Ask Saarthi &#8594;'}}</button></div>
      </form>
    </div>
    <p class="demo-note">Voice input and spoken answers will be added with Saaras and Bulbul integration.</p>
  </section>
  `
})
export class TutorPage {
  private http = inject(HttpClient);
  question = ''; language = 'English'; answer = ''; lastQuestion = ''; error = ''; loading = false; mode = '';
  send(): void {
    const text = this.question.trim();
    if (text.length < 2 || this.loading) return;
    this.lastQuestion = text; this.answer = ''; this.error = ''; this.loading = true;
    this.http.post<{answer:string; mode:string}>(`${API_BASE_URL}/api/tutor/chat`, {message:text, language:this.language})
      .subscribe({
        next: result => { this.answer = result.answer; this.mode = result.mode; this.loading = false; this.question = ''; },
        error: () => { this.error = 'Could not reach the learning service. Check that the backend is running and try again.'; this.loading = false; }
      });
  }
  onEnter(event: Event): void {
    const keyboardEvent = event as KeyboardEvent;
    if (!keyboardEvent.shiftKey) { keyboardEvent.preventDefault(); this.send(); }
  }
}

@Component({
  standalone: true,
  imports: [RouterLink],
  template: `
  <article class="legal-page">
    <a routerLink="/" class="back-link">&#8592; Back to home</a>
    <span class="eyebrow">Saarthi AI &#183; LEGAL</span><h1>Privacy Policy</h1>
    <p class="legal-updated">Draft policy &#183; Last updated: 25 December 2026</p>
    <p>This Privacy Policy explains how Saarthi AI ("we", "our" or "the service") intends to collect, use and protect information when you use the Saarthi AI application. This is a project-stage policy and will be updated before public account registration is enabled.</p>
    <h2>1. Information we may collect</h2><p>When account features are enabled, we may collect information such as your name, email address, authentication identifiers and account preferences. Questions and learning interactions may be processed to provide the tutoring service.</p>
    <h2>2. How information is used</h2><p>Information may be used to operate the service, respond to learning requests, maintain account security, improve reliability and provide requested features.</p>
    <h2>3. AI and third-party processing</h2><p>Saarthi AI is designed to use Sarvam AI services for selected language and speech features. Information sent to an AI provider may be processed under that provider's applicable terms and privacy policy. Do not submit passwords, financial information or other sensitive personal information in learning prompts.</p>
    <h2>4. Voice and audio</h2><p>Voice features are planned. If enabled, audio may be sent to a speech-processing service to produce a transcript or spoken response. The applicable collection and retention details will be disclosed before those features are activated.</p>
    <h2>5. Storage and security</h2><p>We intend to use reasonable technical and organisational safeguards. No online service can guarantee absolute security. Account storage, retention periods and deletion controls will be documented when the production backend is ready.</p>
    <h2>6. Sharing and disclosure</h2><p>We do not intend to sell personal information. Data may be processed by service providers necessary to operate requested features, or disclosed where required by applicable law.</p>
    <h2>7. Your choices</h2><p>When account management is available, users will be able to request access, correction or deletion of account information, subject to applicable law and technical requirements.</p>
    <h2>8. Children's privacy</h2><p>Saarthi AI is not designed to knowingly collect personal information from children without appropriate authorisation. A parent or guardian may contact the project team if they believe a child has provided personal information.</p>
    <h2>9. Policy changes and contact</h2><p>This policy may change as the application develops. Material changes will be reflected on this page. A verified contact channel will be published before public launch.</p>
    <p class="legal-disclaimer">This draft describes intended practices, not a claim of legal certification or completed production compliance. It must be reviewed and aligned with actual data handling before public launch.</p>
  </article>
  `
})
export class PrivacyPage {}

@Component({
  standalone: true,
  imports: [RouterLink],
  template: `
  <article class="legal-page">
    <a routerLink="/" class="back-link">&#8592; Back to home</a>
    <span class="eyebrow">Saarthi AI &#183; LEGAL</span><h1>Terms of Service</h1>
    <p class="legal-updated">Draft terms &#183; Last updated: 25 December 2026</p>
    <p>These Terms govern access to Saarthi AI ("the service"). By using the service, you agree to follow these Terms and applicable laws. These project-stage terms must be reviewed before public launch.</p>
    <h2>1. Purpose of the service</h2><p>Saarthi AI is an educational learning companion intended to help users explore topics, ask questions and practise concepts. It is not a substitute for qualified professional, medical, legal or financial advice.</p>
    <h2>2. Accounts and security</h2><p>You are responsible for keeping your account credentials secure and for activity conducted through your account. You must provide accurate information when account registration becomes available and notify the service team of suspected unauthorised access.</p>
    <h2>3. Acceptable use</h2><p>You must not use the service to violate laws, infringe others' rights, distribute harmful or malicious content, attempt unauthorised access, disrupt the service, or misuse AI features.</p>
    <h2>4. AI-generated responses</h2><p>AI responses may be incomplete, inaccurate or outdated. You should verify important information using reliable sources. You remain responsible for how you use generated content.</p>
    <h2>5. Intellectual property</h2><p>The Saarthi AI name, original branding and application materials are protected to the extent permitted by applicable law. You retain rights in content you submit, while granting only the limited permissions necessary to process it for the service.</p>
    <h2>6. Availability and changes</h2><p>Features may change during development. The service may be unavailable, modified or discontinued. We do not promise uninterrupted access or a particular learning outcome.</p>
    <h2>7. Third-party services</h2><p>Some features may rely on third-party services, including Sarvam AI. Their own terms and policies may apply when you use those features.</p>
    <h2>8. Suspension and termination</h2><p>Access may be restricted where necessary to protect users, the service or comply with law. Account deletion and related procedures will be documented when account functionality is released.</p>
    <h2>9. Changes and contact</h2><p>We may revise these Terms as the product develops. Continued use after updated Terms take effect constitutes acceptance where permitted by law. A verified contact channel will be provided before public launch.</p>
    <p class="legal-disclaimer">These are preliminary project terms, not legal advice. They require review against the final product, operating entity and applicable laws before public release.</p>
  </article>
  `
})
export class TermsPage {}

@Component({
  standalone: true,
  imports: [RouterLink],
  template: `<section class="not-found"><span class="eyebrow">404 &#183; PAGE NOT FOUND</span><h1>That page isn't here.</h1><p>The page may have moved or the address may be incorrect.</p><a routerLink="/" class="button">Back to home</a></section>`
})
export class NotFoundPage {}





