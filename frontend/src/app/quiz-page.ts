import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { API_BASE_URL } from './api';

interface QuizQuestion {
  question: string;
  options: string[];
}
interface QuizResult extends QuizQuestion {
  selected_index: number;
  correct_index: number;
  correct: boolean;
  explanation: string;
}
interface RecentQuiz {
  id: number;
  topic: string;
  language: string;
  created_at: string;
  score: number | null;
  total: number | null;
  attempted_at: string | null;
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  styles: [`
    .page{width:min(980px,calc(100% - 40px));margin:0 auto;padding:38px 0 80px}
    .back{display:inline-block;color:var(--muted);font-size:12px;text-decoration:none;margin-bottom:22px}
    .head{margin-bottom:26px}.eyebrow{font-size:10px;font-weight:800;letter-spacing:1.5px;color:var(--brand)}
    h1{font-size:clamp(30px,4vw,42px);margin:8px 0}.sub{font-size:13px;color:var(--muted);margin:0}
    .panel{padding:22px;border:1px solid var(--border);border-radius:14px;background:var(--surface);box-shadow:var(--shadow);margin-bottom:20px}
    .form{display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:12px;align-items:end}
    label{display:block;color:var(--muted);font-size:11px;font-weight:700;margin-bottom:7px}
    input,select{width:100%;height:42px;padding:0 11px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font:inherit;font-size:12px}
    button{cursor:pointer;font:inherit}.primary{height:42px;padding:0 17px;border:0;border-radius:8px;background:var(--brand);color:white;font-size:12px;font-weight:800}
    button:disabled{opacity:.5;cursor:not-allowed}.error{color:var(--danger);font-size:12px;margin:12px 0 0}
    .quiz-title{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:18px}
    .quiz-title h2{font-size:19px;margin:0}.mode{font-size:10px;color:var(--muted)}
    .question{padding:17px 0;border-top:1px solid var(--border)}.question:first-child{border-top:0}
    .q-number{font-size:10px;color:var(--brand);font-weight:800;letter-spacing:1px}.question h3{font-size:14px;line-height:1.6;margin:8px 0 12px}
    .options{display:grid;grid-template-columns:1fr 1fr;gap:8px}
    .option{text-align:left;padding:11px 12px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font-size:12px;line-height:1.5}
    .option.selected{border-color:var(--brand);background:var(--brand-soft)}
    .option.correct{border-color:#399b70;background:rgba(57,155,112,.1)}.option.wrong{border-color:var(--danger);background:rgba(220,80,80,.08)}
    .submit{margin-top:16px}.score{font-size:30px;font-weight:800;margin:4px 0}.score-note{font-size:12px;color:var(--muted)}
    .explanation{margin-top:10px;padding:10px 12px;border-left:2px solid var(--brand);background:var(--bg);border-radius:0 8px 8px 0;font-size:12px;line-height:1.6}
    .recent h2{font-size:17px;margin:0 0 12px}.recent-row{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-top:1px solid var(--border);font-size:12px}
    .recent-row small{display:block;color:var(--muted);margin-top:4px}.empty{font-size:12px;color:var(--muted);padding:8px 0}
    @media(max-width:720px){.form{grid-template-columns:1fr 1fr}.form .topic-field{grid-column:1/-1}.form .primary{width:100%}}
    @media(max-width:480px){.options{grid-template-columns:1fr}.panel{padding:16px}.page{width:calc(100% - 28px)}}
  `],
  template: `
    <main class="page">
      <a routerLink="/learn" class="back">← Back to learning space</a>
      <header class="head"><span class="eyebrow">PRACTISE WHAT YOU LEARN</span><h1>Knowledge check</h1><p class="sub">Create a short quiz, test your understanding and review every explanation.</p></header>

      <section class="panel">
        <form class="form" (ngSubmit)="generate()">
          <div class="topic-field"><label for="quiz-topic">What do you want to practise?</label><input id="quiz-topic" name="topic" [(ngModel)]="topic" maxlength="100" placeholder="e.g. Photosynthesis, Java, Indian history" required minlength="2"></div>
          <div><label for="quiz-language">Language</label><select id="quiz-language" name="language" [(ngModel)]="language"><option>English</option><option>Hindi</option><option>Bengali</option><option>Tamil</option><option>Telugu</option><option>Marathi</option></select></div>
          <div><label for="quiz-difficulty">Difficulty</label><select id="quiz-difficulty" name="difficulty" [(ngModel)]="difficulty"><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></div>
          <button class="primary" type="submit" [disabled]="generating || topic.trim().length < 2">{{ generating ? 'Creating...' : 'Create quiz' }}</button>
        </form>
        @if (error) { <p class="error" role="alert">{{ error }}</p> }
      </section>

      @if (questions.length) {
        <section class="panel">
          <div class="quiz-title"><div><span class="eyebrow">{{ quizTopic }}</span><h2>{{ submitted ? 'Your results' : 'Five questions' }}</h2></div><span class="mode">{{ quizMode === 'sarvam' ? 'Sarvam AI · 105B' : 'Preview mode' }}</span></div>
          @if (submitted) {
            <p class="score">{{ score }} / {{ results.length }}</p><p class="score-note">Your answers are saved to your learning history.</p>
          }
          @for (question of questions; track $index; let i = $index) {
            <article class="question">
              <span class="q-number">QUESTION {{ i + 1 }} / 5</span>
              <h3>{{ question.question }}</h3>
              <div class="options">
                @for (option of question.options; track $index; let j = $index) {
                  <button type="button" class="option"
                    [class.selected]="answers[i] === j"
                    [class.correct]="submitted && results[i]?.correct_index === j"
                    [class.wrong]="submitted && answers[i] === j && !results[i]?.correct"
                    [disabled]="submitted || submitting || generating"
                    (click)="select(i,j)">{{ option }}</button>
                }
              </div>
              @if (submitted) { <div class="explanation"><strong>{{ results[i].correct ? 'Correct' : 'Not quite' }}.</strong> {{ results[i].explanation }}</div> }
            </article>
          }
          @if (!submitted) { <button class="primary submit" type="button" [disabled]="submitting || generating || !allAnswered" (click)="submit()">{{ submitting ? 'Checking answers...' : 'Submit answers' }}</button> }
          @if (submitted) { <button class="primary submit" type="button" [disabled]="generating" (click)="reset()">Create another quiz</button> }
        </section>
      }

      <section class="panel recent">
        <h2>Recent quizzes</h2>
        @for (item of recent; track item.id) {
          <div class="recent-row"><div><strong>{{ item.topic }}</strong><small>{{ formatDate(item.created_at) }} · {{ item.language }}</small></div><strong>{{ item.score === null ? 'Not attempted' : item.score + ' / ' + item.total }}</strong></div>
        } @empty { <p class="empty">Your completed quizzes will appear here.</p> }
      </section>
    </main>
  `
})
export class QuizPage implements OnInit {
  private http = inject(HttpClient);
  private readonly token = sessionStorage.getItem('saarthi_access_token') ?? '';
  topic = '';
  language = 'English';
  difficulty = 'medium';
  quizTopic = '';
  quizMode = 'mock';
  questions: QuizQuestion[] = [];
  answers: Array<number | null> = [];
  results: QuizResult[] = [];
  recent: RecentQuiz[] = [];
  generating = false;
  submitting = false;
  submitted = false;
  error = '';

  ngOnInit(): void { this.loadRecent(); }

  get score(): number { return this.results.filter(item => item.correct).length; }
  get allAnswered(): boolean { return this.answers.length === 5 && this.answers.every(answer => answer !== null); }

  generate(): void {
    if (this.generating || this.topic.trim().length < 2) return;
    this.generating = true;
    this.error = '';
    this.http.post<{quiz:{id:number;topic:string};questions:QuizQuestion[];mode:string}>(
      `${API_BASE_URL}/api/quizzes/generate`,
      { topic: this.topic.trim(), language: this.language, difficulty: this.difficulty },
      { headers: { Authorization: `Bearer ${this.token}` } }
    ).subscribe({
      next: response => {
        this.quizId = response.quiz.id;
        this.quizTopic = response.quiz.topic;
        this.questions = response.questions;
        this.quizMode = response.mode;
        this.results = [];
        this.submitted = false;
        this.answers = this.questions.map(() => null);
        this.generating = false;
      },
      error: error => {
        this.generating = false;
        this.error = error?.error?.detail || 'Could not create this quiz. Please try again.';
      }
    });
  }

  private quizId: number | null = null;

  select(question: number, option: number): void {
    if (!this.submitted) this.answers[question] = option;
  }

  submit(): void {
    if (this.generating || this.submitting || this.submitted || this.quizId === null || this.answers.some(a => a === null)) return;
    this.submitting = true;
    this.error = '';
    this.http.post<{attempt:unknown;results:QuizResult[]}>(
      `${API_BASE_URL}/api/quizzes/${this.quizId}/submit`,
      { answers: this.answers },
      { headers: { Authorization: `Bearer ${this.token}` } }
    ).subscribe({
      next: response => {
        this.results = response.results;
        this.submitted = true;
        this.submitting = false;
        this.loadRecent();
      },
      error: error => {
        this.submitting = false;
        this.error = error?.error?.detail || 'Could not submit your answers. Please try again.';
      }
    });
  }

  reset(): void {
    this.questions = [];
    this.results = [];
    this.answers = [];
    this.quizId = null;
    this.submitted = false;
    this.error = '';
    this.loadRecent();
  }

  formatDate(value: string): string {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? 'Recently created' : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }

  private loadRecent(): void {
    this.http.get<{items:RecentQuiz[]}>(`${API_BASE_URL}/api/quizzes/recent`, {
      headers: { Authorization: `Bearer ${this.token}` }
    }).subscribe({
      next: response => this.recent = response.items,
      error: () => { this.recent = []; }
    });
  }
}
