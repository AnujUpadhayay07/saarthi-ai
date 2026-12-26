import { Routes, CanActivateFn, Router } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, map, of } from 'rxjs';
import { API_BASE_URL } from './api';

const requireAuth: CanActivateFn = () => {
  const token = sessionStorage.getItem('saarthi_access_token');
  const router = inject(Router);

  if (!token) return router.createUrlTree(['/login']);

  return inject(HttpClient).get(
    `${API_BASE_URL}/api/auth/me`,
    { headers: { Authorization: `Bearer ${token}` } }
  ).pipe(
    map(() => true),
    catchError(() => {
      sessionStorage.removeItem('saarthi_access_token');
      return of(router.createUrlTree(['/login']));
    })
  );
};
import {
  LandingPage, LoginPage, SignupPage, ForgotPasswordPage, GithubCallbackPage,
  PrivacyPage, TermsPage, NotFoundPage
} from './pages';
import { DashboardPage } from './dashboard-page';
import { TutorPage } from './tutor-page';
import { QuizPage } from './quiz-page';

export const routes: Routes = [
  { path: '', component: LandingPage, title: 'Saarthi AI — Learn at your pace' },
  { path: 'login', component: LoginPage, title: 'Log in — Saarthi AI' },
  { path: 'signup', component: SignupPage, title: 'Create account — Saarthi AI' },
  { path: 'auth/callback', component: GithubCallbackPage, title: 'GitHub sign-in — Saarthi AI' },
  { path: 'forgot-password', component: ForgotPasswordPage, title: 'Reset password — Saarthi AI' },
  { path: 'learn', component: DashboardPage, canActivate: [requireAuth], title: 'Your learning space — Saarthi AI' },
  { path: 'tutor', component: TutorPage, canActivate: [requireAuth], title: 'AI Tutor — Saarthi AI' },
  { path: 'quiz', component: QuizPage, canActivate: [requireAuth], title: 'Knowledge check — Saarthi AI' },
  { path: 'privacy-policy', component: PrivacyPage, title: 'Privacy Policy — Saarthi AI' },
  { path: 'terms', component: TermsPage, title: 'Terms & Legal — Saarthi AI' },
  { path: '**', component: NotFoundPage, title: 'Page not found — Saarthi AI' }
];