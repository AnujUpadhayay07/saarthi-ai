import { Component, signal, OnDestroy } from '@angular/core';
import {
  Router, RouterLink, RouterLinkActive, RouterOutlet,
  NavigationStart, NavigationEnd, NavigationCancel, NavigationError
} from '@angular/router';
import { Subscription } from 'rxjs';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App implements OnDestroy {
  theme = signal<'light' | 'dark'>('light');
  isLoading = signal(true);

  private routerSubscription: Subscription;
  private loaderTimer?: ReturnType<typeof setTimeout>;

  constructor(public router: Router) {
    const saved = localStorage.getItem('saarthi-theme') ?? localStorage.getItem('seekho-theme');
    this.theme.set(saved === 'dark' ? 'dark' : 'light');
    this.applyTheme();

    this.routerSubscription = this.router.events.subscribe(event => {
      if (event instanceof NavigationStart) {
        this.clearLoaderTimer();
        this.isLoading.set(true);
      }

      if (
        event instanceof NavigationEnd ||
        event instanceof NavigationCancel ||
        event instanceof NavigationError
      ) {
        this.hideLoaderAfterDelay();
      }
    });

    this.hideLoaderAfterDelay(550);
  }

  get isLanding(): boolean {
    return this.router.url === '/' || this.router.url === '';
  }

  get isAuth(): boolean {
    return ['/login', '/signup', '/forgot-password', '/auth/callback'].includes(this.router.url.split('?')[0]);
  }

  toggleTheme(): void {
    this.theme.update(value => value === 'light' ? 'dark' : 'light');
    localStorage.setItem('saarthi-theme', this.theme());
    this.applyTheme();
  }

  private applyTheme(): void {
    document.documentElement.setAttribute('data-theme', this.theme());
    document.documentElement.style.colorScheme = this.theme();
  }

  private clearLoaderTimer(): void {
    if (this.loaderTimer) {
      clearTimeout(this.loaderTimer);
      this.loaderTimer = undefined;
    }
  }

  private hideLoaderAfterDelay(delay = 300): void {
    this.clearLoaderTimer();
    this.loaderTimer = setTimeout(() => {
      this.isLoading.set(false);
      this.loaderTimer = undefined;
    }, delay);
  }

  ngOnDestroy(): void {
    this.clearLoaderTimer();
    this.routerSubscription.unsubscribe();
  }
}
