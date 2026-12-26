import { Component, OnInit, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { API_BASE_URL } from './api';

interface LearningSummary {
  user: { id: number; name: string; email: string };
  total_minutes: number;
  sessions_count: number;
  today_minutes: number;
  recent_sessions: Array<{ id: number; minutes: number; topic: string; created_at: string }>;
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  styles: [`
    .learn-page{width:min(1120px,calc(100% - 48px));margin:0 auto;padding:48px 0 90px}
    .welcome{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;margin-bottom:32px}
    .welcome h1{font-size:clamp(32px,4vw,46px);margin:10px 0 8px}
    .welcome p{margin:0;font-size:14px}
    .welcome-chip{display:inline-flex;align-items:center;gap:8px;padding:9px 12px;border:1px solid var(--border);border-radius:9px;background:var(--surface);color:var(--muted);font-size:12px}
    .welcome-chip span{width:7px;height:7px;border-radius:50%;background:#45a477}
    .continue-card{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:28px 30px;border-radius:14px;background:var(--brand);color:#fff;text-decoration:none;box-shadow:var(--shadow);transition:transform .18s}
    .continue-card:hover{transform:translateY(-2px)}
    .continue-card p{margin:8px 0 0;color:rgba(255,255,255,.78);font-size:13px}
    .continue-card h2{margin:9px 0 0;color:#fff;font-size:26px}
    .continue-kicker{font-size:10px;font-weight:800;letter-spacing:.13em;color:rgba(255,255,255,.75)}
    .continue-icon{display:grid;place-items:center;flex:0 0 52px;width:52px;height:52px;border:1px solid rgba(255,255,255,.35);border-radius:13px;font-size:25px}
    .stats{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;margin:20px 0 42px}
    .stat{padding:20px 22px;border:1px solid var(--border);border-radius:11px;background:var(--surface)}
    .stat-label{color:var(--muted);font-size:11px;font-weight:700;letter-spacing:.06em}
    .stat-value{display:block;margin-top:7px;font-family:Manrope,sans-serif;font-size:30px;font-weight:800;letter-spacing:-.05em}
    .stat-foot{color:var(--muted);font-size:11px}
    .section-title{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:16px}
    .section-title h2{margin:6px 0 0;font-size:23px}
    .section-title p{margin:0;font-size:12px}
    .goal-card{padding:23px 25px;border:1px solid var(--border);border-radius:12px;background:var(--surface);margin-bottom:38px}
    .goal-head{display:flex;align-items:center;justify-content:space-between;gap:15px}
    .goal-head strong{font-size:14px}
    .goal-select{padding:8px 10px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font-size:12px}
    .progress-track{height:9px;margin:18px 0 9px;border-radius:20px;background:var(--surface-soft);overflow:hidden}
    .progress-track span{display:block;height:100%;border-radius:inherit;background:var(--brand);transition:width .25s}
    .goal-meta{display:flex;justify-content:space-between;gap:10px;color:var(--muted);font-size:11px}
    .goal-actions{display:flex;align-items:center;gap:12px;margin-top:17px;flex-wrap:wrap}
    .goal-actions button{padding:9px 13px;border:1px solid var(--brand);border-radius:8px;background:var(--brand);color:#fff;font-size:12px;font-weight:700;cursor:pointer}
    .goal-actions button:disabled{opacity:.5;cursor:not-allowed}
    .goal-actions small{color:var(--muted);font-size:11px}
    .explore-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:40px}
    .topic{padding:19px;border:1px solid var(--border);border-radius:11px;background:var(--surface);color:var(--text);text-decoration:none;transition:border-color .18s,transform .18s}
    .topic:hover{border-color:var(--brand);transform:translateY(-2px)}
    .topic-number{color:var(--brand);font-size:10px;font-weight:800;letter-spacing:.1em}
    .topic h3{margin:16px 0 6px;font-size:16px}
    .topic p{margin:0;font-size:11px;line-height:1.6}
    .recent{border:1px solid var(--border);border-radius:11px;background:var(--surface);overflow:hidden}
    .recent-row{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:14px 18px;border-top:1px solid var(--border)}
    .recent-row:first-child{border-top:0}
    .recent-row strong{display:block;font-size:12px}
    .recent-row small{color:var(--muted);font-size:10px}
    .minutes{white-space:nowrap;color:var(--brand);font-size:11px;font-weight:800}
    .empty{padding:22px;color:var(--muted);font-size:12px}
    .notice{margin:15px 0;padding:12px 14px;border:1px solid var(--border);border-radius:9px;color:var(--muted);font-size:12px}
    .notice.error{border-color:var(--danger);color:var(--danger)}
    @media(max-width:760px){.explore-grid{grid-template-columns:repeat(2,1fr)}.welcome{align-items:flex-start;flex-direction:column}.stats{gap:9px}.stat{padding:15px}.stat-value{font-size:25px}}
    @media(max-width:480px){.learn-page{width:calc(100% - 32px);padding-top:30px}.continue-card{padding:21px}.continue-card h2{font-size:21px}.stats{grid-template-columns:1fr 1fr}.stats .stat:last-child{grid-column:1/-1}.goal-card{padding:17px}.explore-grid{gap:9px}.topic{padding:14px}}
  `],
  template: `
    <section class="learn-page">
      <header class="welcome">
        <div>
          <span class="eyebrow">YOUR LEARNING SPACE</span>
          <h1>{{ greeting }}, {{ displayName }}.</h1>
          <p>One good question can take you somewhere new. What will you explore today?</p>
        </div>
        <span class="welcome-chip"><span></span> Your space is ready</span>
      </header>

      <a routerLink="/tutor" class="continue-card">
        <div>
          <span class="continue-kicker">PICK UP YOUR CURIOSITY</span>
          <h2>Ask Saarthi AI</h2>
          <p>Explore a concept, clear a doubt or start learning something new.</p>
        </div>
        <span class="continue-icon" aria-hidden="true">&#8594;</span>
      </a>

      @if (error) { <p class="notice error" role="alert">{{ error }}</p> }
      @if (loading) { <p class="notice">Loading your learning activity...</p> }

      <div class="stats" aria-label="Learning statistics">
        <article class="stat"><span class="stat-label">LEARNING TIME</span><strong class="stat-value">{{ totalHours }}</strong><span class="stat-foot">Hours and minutes in total</span></article>
        <article class="stat"><span class="stat-label">SESSIONS</span><strong class="stat-value">{{ summary?.sessions_count ?? 0 }}</strong><span class="stat-foot">Learning sessions completed</span></article>
        <article class="stat"><span class="stat-label">TODAY</span><strong class="stat-value">{{ summary?.today_minutes ?? 0 }}<small style="font-size:13px;font-weight:600"> min</small></strong><span class="stat-foot">Time spent learning today</span></article>
      </div>

      <section class="goal-card">
        <div class="goal-head">
          <div><span class="eyebrow">A LITTLE EVERY DAY</span><div style="margin-top:5px"><strong>Daily learning goal</strong></div></div>
          <select class="goal-select" [ngModel]="goalMinutes" (ngModelChange)="setGoal($event)" aria-label="Daily learning goal">
            <option [ngValue]="15">15 min / day</option><option [ngValue]="30">30 min / day</option><option [ngValue]="45">45 min / day</option><option [ngValue]="60">60 min / day</option>
          </select>
        </div>
        <div class="progress-track" role="progressbar" [attr.aria-valuenow]="todayMinutes" aria-valuemin="0" [attr.aria-valuemax]="goalMinutes" aria-label="Today's learning goal progress"><span [style.width.%]="progressPercent"></span></div>
        <div class="goal-meta"><strong>{{ todayMinutes }} / {{ goalMinutes }} minutes</strong><span>{{ remainingMinutes ? remainingMinutes + ' minutes to go' : 'Daily goal reached' }}</span></div>
        <div class="goal-actions">
          <button type="button" (click)="logSession()" [disabled]="saving || remainingMinutes === 0">{{ saving ? 'Saving...' : 'Log 15-minute session' }}</button>
          <small>Only log time after completing a learning session. Progress is saved to your account.</small>
        </div>
      </section>

      <section class="continue-card" style="margin:0 0 28px">
        <div><span class="eyebrow">CHECK YOUR UNDERSTANDING</span><h2>Ready for a quick challenge?</h2><p>Create a five-question quiz, get your score and review explanations.</p></div>
        <a routerLink="/quiz" class="continue-link">Practise with a quiz <span>→</span></a>
      </section>

      <div class="section-title"><div><span class="eyebrow">EXPLORE A SUBJECT</span><h2>Where should we begin?</h2></div></div>
      <div class="explore-grid">
        <a routerLink="/tutor" [queryParams]="{topic:'Science'}" class="topic"><span class="topic-number">01 / DISCOVER</span><h3>Science</h3><p>Understand the world around you.</p></a>
        <a routerLink="/tutor" [queryParams]="{topic:'Technology'}" class="topic"><span class="topic-number">02 / EXPLORE</span><h3>Technology</h3><p>Learn the ideas shaping tomorrow.</p></a>
        <a routerLink="/tutor" [queryParams]="{topic:'Mathematics'}" class="topic"><span class="topic-number">03 / PRACTISE</span><h3>Mathematics</h3><p>Work through problems step by step.</p></a>
        <a routerLink="/tutor" [queryParams]="{topic:'General knowledge'}" class="topic"><span class="topic-number">04 / LEARN</span><h3>General knowledge</h3><p>Build a wider view of the world.</p></a>
      </div>

      <div class="section-title"><div><span class="eyebrow">YOUR ACTIVITY</span><h2>Recent learning sessions</h2></div><p>Saved to your account</p></div>
      <section class="recent">
        @for (item of summary?.recent_sessions ?? []; track item.id) {
          <div class="recent-row"><div><strong>{{ item.topic }}</strong><small>{{ formatDate(item.created_at) }}</small></div><span class="minutes">{{ item.minutes }} min</span></div>
        } @empty {
          <p class="empty">Your completed sessions will appear here. Start with a question and log your first session.</p>
        }
      </section>
    </section>
  `
})
export class DashboardPage implements OnInit {
  private http = inject(HttpClient);
  summary: LearningSummary | null = null;
  loading = true;
  saving = false;
  error = '';
  goalMinutes = 30;
  private readonly token = sessionStorage.getItem('saarthi_access_token') ?? '';

  ngOnInit(): void {
    const savedGoal = Number(localStorage.getItem('saarthi-daily-goal'));
    if ([15, 30, 45, 60].includes(savedGoal)) this.goalMinutes = savedGoal;
    this.loadSummary();
  }

  get displayName(): string {
    return this.summary?.user?.name?.trim().split(/\s+/)[0] || 'Learner';
  }

  get greeting(): string {
    const hour = new Date().getHours();
    return hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  }

  get todayMinutes(): number { return this.summary?.today_minutes ?? 0; }
  get remainingMinutes(): number { return Math.max(0, this.goalMinutes - this.todayMinutes); }
  get progressPercent(): number { return Math.min(100, Math.round(this.todayMinutes / this.goalMinutes * 100)); }
  get totalHours(): string {
    const total = this.summary?.total_minutes ?? 0;
    return total >= 60 ? `${Math.floor(total / 60)}h ${total % 60}m` : `${total}m`;
  }

  setGoal(value: number): void {
    this.goalMinutes = Number(value);
    localStorage.setItem('saarthi-daily-goal', String(this.goalMinutes));
  }

  logSession(): void {
    if (this.saving || this.remainingMinutes === 0) return;
    this.saving = true;
    this.error = '';
    this.http.post<{session: unknown}>(`${API_BASE_URL}/api/learning/sessions`, {
      minutes: Math.min(15, this.remainingMinutes),
      topic: 'General learning'
    }, { headers: { Authorization: `Bearer ${this.token}` } }).subscribe({
      next: () => { this.saving = false; this.loadSummary(); },
      error: error => {
        this.saving = false;
        this.error = error?.error?.detail || 'Could not save this session. Please try again.';
      }
    });
  }

  formatDate(value: string): string {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? 'Recently completed' : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }

  private localDate(): string {
    const now = new Date();
    const month = String(now.getMonth() + 1).padStart(2, '0');
    const day = String(now.getDate()).padStart(2, '0');
    return `${now.getFullYear()}-${month}-${day}`;
  }

  private loadSummary(): void {
    this.loading = true;
    this.http.get<LearningSummary>(`${API_BASE_URL}/api/learning/summary`, {
      headers: { Authorization: `Bearer ${this.token}` },
      params: { local_date: this.localDate() }
    }).subscribe({
      next: result => { this.summary = result; this.loading = false; },
      error: error => {
        this.loading = false;
        this.error = error?.error?.detail || 'Could not load your learning activity. Please refresh the page.';
      }
    });
  }
}
