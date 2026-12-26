import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { API_BASE_URL } from './api';

interface QuizQuestion { question: string; options: string[]; }
interface QuizResult extends QuizQuestion {
  selected_index: number | null;
  correct_index: number;
  correct: boolean;
  explanation: string;
}
interface RecentQuiz {
  id: number; topic: string; language: string; created_at: string;
  score: number | null; total: number | null; attempted_at: string | null;
  audience?: string; grade_level?: string; exam?: string; subject?: string;
  elapsed_seconds?: number | null; correct_count?: number | null;
  wrong_count?: number | null; unanswered_count?: number | null;
}
interface QuizSettings {
  duration_seconds: number; marks_correct: number; marks_incorrect: number;
}
interface QuizSummary {
  correct: number; wrong: number; unanswered: number; attempted: number;
  score: number; max_score: number; elapsed_seconds: number; duration_seconds: number;
  marks_correct: number; marks_incorrect: number;
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  styles: [`
    .page{width:min(1040px,calc(100% - 40px));margin:0 auto;padding:38px 0 80px}
    .back{display:inline-block;color:var(--muted);font-size:12px;text-decoration:none;margin-bottom:22px}
    .head{margin-bottom:26px}.eyebrow{font-size:10px;font-weight:800;letter-spacing:1.5px;color:var(--brand)}
    h1{font-size:clamp(30px,4vw,42px);margin:8px 0}.sub{font-size:13px;color:var(--muted);margin:0}
    .panel{padding:22px;border:1px solid var(--border);border-radius:14px;background:var(--surface);box-shadow:var(--shadow);margin-bottom:20px}
    .form-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;align-items:end}
    label{display:block;color:var(--muted);font-size:11px;font-weight:700;margin-bottom:7px}
    input,select{width:100%;height:42px;padding:0 11px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font:inherit;font-size:12px}
    button{cursor:pointer;font:inherit}.primary{min-height:42px;padding:0 17px;border:0;border-radius:8px;background:var(--brand);color:white;font-size:12px;font-weight:800}
    .secondary{min-height:40px;padding:0 15px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12px;font-weight:700}
    button:disabled{opacity:.5;cursor:not-allowed}.error{color:var(--danger);font-size:12px;margin:12px 0 0}
    .actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}
    .quiz-title{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:18px}
    .quiz-title h2{font-size:19px;margin:0}.mode{font-size:10px;color:var(--muted)}
    .setup-summary{display:flex;gap:18px;flex-wrap:wrap;margin-top:14px;color:var(--muted);font-size:11px}
    .timerbar{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:13px 15px;margin-bottom:12px;border-radius:10px;background:var(--bg);border:1px solid var(--border)}
    .timer{font-variant-numeric:tabular-nums;font-size:22px;font-weight:800}.timer.warning{color:var(--danger)}
    .question{padding:17px 0;border-top:1px solid var(--border)}.question:first-child{border-top:0}
    .q-number{font-size:10px;color:var(--brand);font-weight:800;letter-spacing:1px}.question h3{font-size:14px;line-height:1.6;margin:8px 0 12px}
    .options{display:grid;grid-template-columns:1fr 1fr;gap:8px}
    .option{text-align:left;padding:11px 12px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font-size:12px;line-height:1.5}
    .option.selected{border-color:var(--brand);background:var(--brand-soft)}
    .option.correct{border-color:#399b70;background:rgba(57,155,112,.1)}.option.wrong{border-color:var(--danger);background:rgba(220,80,80,.08)}
    .score{font-size:30px;font-weight:800;margin:4px 0}.score-note{font-size:12px;color:var(--muted)}
    .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:16px 0}
    .stat{padding:13px;border:1px solid var(--border);border-radius:9px;background:var(--bg)}
    .stat small{display:block;color:var(--muted);font-size:10px}.stat strong{display:block;margin-top:5px;font-size:20px}
    .explanation{margin-top:10px;padding:10px 12px;border-left:2px solid var(--brand);background:var(--bg);border-radius:0 8px 8px 0;font-size:12px;line-height:1.6}
    .recent h2{font-size:17px;margin:0 0 12px}.recent-row{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-top:1px solid var(--border);font-size:12px}
    .recent-row small{display:block;color:var(--muted);margin-top:4px}.empty{font-size:12px;color:var(--muted);padding:8px 0}
    @media(max-width:760px){.form-grid{grid-template-columns:1fr 1fr}.stats{grid-template-columns:1fr 1fr}}
    @media(max-width:480px){.options{grid-template-columns:1fr}.panel{padding:16px}.page{width:calc(100% - 28px)}.form-grid{grid-template-columns:1fr}}
  `],
  template: `
    <main class="page">
      <a routerLink="/learn" class="back">← Back to learning space</a>
      <header class="head"><span class="eyebrow">PERSONALISED PRACTICE</span><h1>Build your quiz</h1><p class="sub">Choose your learning path and Saarthi AI will prepare a level-appropriate practice test.</p></header>

      @if (!questions.length) {
        <section class="panel">
          <form (ngSubmit)="generate()">
            <div class="form-grid">
              <div><label for="audience">I am learning for</label><select id="audience" name="audience" [(ngModel)]="audience" (ngModelChange)="onAudienceChange()"><option value="school">School</option><option value="college">College / University</option><option value="competitive">Competitive exam</option><option value="skills">Skill learning</option></select></div>
              @if (audience === 'school') {
                <div><label for="grade">Class</label><select id="grade" name="grade" [(ngModel)]="gradeLevel"><option value="Class 9">Class 9</option><option value="Class 10">Class 10</option><option value="Class 11">Class 11</option><option value="Class 12">Class 12</option></select></div>
              } @else if (audience === 'college') {
                <div><label for="grade">Course / year</label><select id="grade" name="grade" [(ngModel)]="gradeLevel"><option value="Undergraduate - Year 1">Undergraduate - Year 1</option><option value="Undergraduate - Year 2">Undergraduate - Year 2</option><option value="Undergraduate - Year 3">Undergraduate - Year 3</option><option value="Undergraduate - Year 4">Undergraduate - Year 4</option><option value="Postgraduate">Postgraduate</option></select></div>
              } @else if (audience === 'competitive') {
                <div><label for="exam">Select exam</label><select id="exam" name="exam" [(ngModel)]="exam" (ngModelChange)="onExamChange()"><option value="JEE Main">JEE Main</option><option value="JEE Advanced">JEE Advanced</option><option value="NEET">NEET UG</option><option value="CUET UG">CUET UG</option><option value="UPSC">UPSC</option><option value="SSC">SSC</option><option value="Banking">Banking</option><option value="Railway">Railway</option></select></div>
              } @else {
                <div><label for="grade">Learning level</label><select id="grade" name="grade" [(ngModel)]="gradeLevel"><option value="Beginner">Beginner</option><option value="Intermediate">Intermediate</option><option value="Advanced">Advanced</option></select></div>
              }
              <div><label for="subject">Subject</label><select id="subject" name="subject" [(ngModel)]="subject"><option value="" disabled>Select subject</option>@for (item of subjectOptions; track item) { <option [value]="item">{{ item }}</option> }</select></div>
              <div><label for="topic">Topic / chapter</label><input id="topic" name="topic" [(ngModel)]="topic" maxlength="100" placeholder="e.g. Trigonometry, Cell Biology, DBMS" required minlength="2"></div>
              <div><label for="difficulty">Difficulty</label><select id="difficulty" name="difficulty" [(ngModel)]="difficulty"><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></div>
              <div><label for="count">Number of questions (minimum 10)</label><select id="count" name="count" [(ngModel)]="questionCount"><option [ngValue]="10">10 questions</option><option [ngValue]="15">15 questions</option><option [ngValue]="20">20 questions</option><option [ngValue]="25">25 questions</option><option [ngValue]="30">30 questions</option><option [ngValue]="40">40 questions</option><option [ngValue]="50">50 questions</option></select></div>
              <div><label for="duration">Time limit</label><select id="duration" name="duration" [(ngModel)]="durationMinutes"><option [ngValue]="10">10 minutes</option><option [ngValue]="15">15 minutes</option><option [ngValue]="20">20 minutes</option><option [ngValue]="30">30 minutes</option><option [ngValue]="45">45 minutes</option><option [ngValue]="60">60 minutes</option><option [ngValue]="90">90 minutes</option></select></div>
              <div><label for="language">Quiz language</label><select id="language" name="language" [(ngModel)]="language"><option>English</option><option>Hindi</option><option>Bengali</option><option>Tamil</option><option>Telugu</option><option>Marathi</option></select></div>
            </div>
            <div class="setup-summary"><span>Minimum 10 questions</span><span>Timer starts only when you press Start quiz</span><span>{{ marksLabel }}</span></div>
            <div class="actions"><button class="primary" type="submit" [disabled]="generating || topic.trim().length < 2 || !subject">{{ generating ? 'Generating your quiz…' : 'Generate quiz' }}</button></div>
          </form>
          @if (error) { <p class="error" role="alert">{{ error }}</p> }
        </section>
      }

      @if (questions.length && !started && !submitted) {
        <section class="panel">
          <div class="quiz-title"><div><span class="eyebrow">YOUR PRACTICE TEST IS READY</span><h2>{{ quizTopic }}</h2></div><span class="mode">{{ quizMode === 'sarvam' ? 'Sarvam AI · 105B' : 'Preview mode' }}</span></div>
          <p class="sub">{{ audienceLabel }} · {{ subject }} · {{ questions.length }} questions · {{ durationMinutes }} minutes</p>
          <p class="sub" style="margin-top:8px">{{ marksLabel }}. Unanswered questions receive 0 marks.</p>
          <div class="actions"><button class="primary" type="button" (click)="startQuiz()">Start quiz</button><button class="secondary" type="button" (click)="reset()">Change settings</button></div>
        </section>
      }

      @if (questions.length && started && !submitted) {
        <section class="panel">
          <div class="timerbar"><div><span class="eyebrow">TIME REMAINING</span><div class="timer" [class.warning]="remainingSeconds <= 60">{{ formatTime(remainingSeconds) }}</div></div><div style="text-align:right"><strong>{{ answeredCount }} / {{ questions.length }}</strong><small style="display:block;color:var(--muted)">Answered</small></div></div>
          @for (question of questions; track $index; let i = $index) {
            <article class="question">
              <span class="q-number">QUESTION {{ i + 1 }} / {{ questions.length }}</span><h3>{{ question.question }}</h3>
              <div class="options">
                @for (option of question.options; track $index; let j = $index) {
                  <button type="button" class="option" [class.selected]="answers[i] === j" [disabled]="submitting" (click)="select(i,j)">{{ option }}</button>
                }
              </div>
            </article>
          }
          <div class="actions"><button class="primary" type="button" [disabled]="submitting" (click)="submit()">{{ submitting ? 'Submitting…' : 'Submit quiz' }}</button><span class="mode">You can submit with unanswered questions.</span></div>
          @if (error) { <p class="error" role="alert">{{ error }}</p> }
        </section>
      }

      @if (submitted && summary) {
        <section class="panel">
          <span class="eyebrow">PRACTICE COMPLETE</span><h2>Your result</h2><p class="score">{{ summary.score }} / {{ summary.max_score }} marks</p>
          <p class="score-note">{{ summary.correct }} correct · {{ summary.wrong }} incorrect · {{ summary.unanswered }} unanswered · completed in {{ formatTime(summary.elapsed_seconds) }}</p>
          <div class="stats">
            <div class="stat"><small>Correct</small><strong>{{ summary.correct }}</strong></div>
            <div class="stat"><small>Incorrect</small><strong>{{ summary.wrong }}</strong></div>
            <div class="stat"><small>Unanswered</small><strong>{{ summary.unanswered }}</strong></div>
            <div class="stat"><small>Accuracy</small><strong>{{ accuracy }}%</strong></div>
          </div>
          <p class="score-note">Marking: {{ summary.marks_correct > 0 ? '+' : '' }}{{ summary.marks_correct }} correct / {{ summary.marks_incorrect }} incorrect.</p>
          @for (item of results; track $index; let i = $index) {
            <article class="question">
              <span class="q-number">QUESTION {{ i + 1 }} / {{ results.length }}</span><h3>{{ item.question }}</h3>
              <div class="options">
                @for (option of item.options; track $index; let j = $index) {
                  <div class="option" [class.correct]="item.correct_index === j" [class.wrong]="item.selected_index === j && !item.correct">{{ option }}</div>
                }
              </div>
              <div class="explanation"><strong>{{ item.correct ? 'Correct' : item.selected_index === null ? 'Not attempted' : 'Incorrect' }}.</strong> Correct answer: {{ item.options[item.correct_index] }}. {{ item.explanation }}</div>
            </article>
          }
          <div class="actions"><button class="primary" type="button" (click)="reset()">Create another quiz</button></div>
        </section>
      }

      <section class="panel recent"><h2>Practice history</h2>
        @for (item of recent; track item.id) {
          <div class="recent-row"><div><strong>{{ item.exam || item.subject || item.topic }} · {{ item.topic }}</strong><small>{{ item.score === null ? 'Not attempted' : 'Completed · ' + formatDate(item.attempted_at || item.created_at) }} · {{ item.elapsed_seconds === null || item.elapsed_seconds === undefined ? '—' : formatTime(item.elapsed_seconds) }}</small></div><strong>{{ item.score === null ? 'Pending' : item.score + ' marks' }}</strong></div>
        } @empty { <p class="empty">Your completed practice tests will appear here.</p> }
      </section>
    </main>
  `
})
export class QuizPage implements OnInit, OnDestroy {
  private http = inject(HttpClient);
  private readonly token = sessionStorage.getItem('saarthi_access_token') ?? '';
  audience = 'school';
  gradeLevel = 'Class 10';
  exam = 'JEE Main';
  subject = 'Mathematics';
  topic = '';
  language = 'English';
  difficulty = 'medium';
  questionCount = 10;
  durationMinutes = 10;
  quizTopic = '';
  quizMode = 'mock';
  questions: QuizQuestion[] = [];
  answers: Array<number | null> = [];
  results: QuizResult[] = [];
  recent: RecentQuiz[] = [];
  settings: QuizSettings | null = null;
  summary: QuizSummary | null = null;
  generating = false;
  submitting = false;
  submitted = false;
  started = false;
  error = '';
  remainingSeconds = 0;
  private startedAt = 0;
  private timer: ReturnType<typeof setInterval> | null = null;
  private quizId: number | null = null;

  ngOnInit(): void { this.loadRecent(); }
  ngOnDestroy(): void { this.stopTimer(); }

  get subjectOptions(): string[] {
    if (this.audience === 'school') return ['Mathematics','Physics','Chemistry','Biology','Science','English','Hindi','Social Science','Computer Science','History','Geography','Economics'];
    if (this.audience === 'college') return ['Programming','Data Structures & Algorithms','DBMS','Operating Systems','Computer Networks','Mathematics','Statistics','Physics','Chemistry','Business Studies','Economics','English'];
    if (this.audience === 'skills') return ['Java','Python','Web Development','Cybersecurity','Artificial Intelligence','Data Science','Communication Skills','Problem Solving'];
    if (this.exam === 'JEE Main' || this.exam === 'JEE Advanced') return ['Physics','Chemistry','Mathematics'];
    if (this.exam === 'NEET') return ['Physics','Chemistry','Biology'];
    if (this.exam === 'CUET UG') return ['English','Hindi','General Aptitude Test','Accountancy','Biology','Business Studies','Chemistry','Economics','Geography','History','Mathematics','Physics','Political Science','Psychology','Sociology'];
    if (this.exam === 'UPSC') return ['History','Geography','Polity','Economy','Environment','Science & Technology','Current Affairs'];
    return ['Quantitative Aptitude','Reasoning','English','General Awareness','Computer Knowledge'];
  }
  get audienceLabel(): string { return this.audience === 'school' ? this.gradeLevel : this.audience === 'college' ? this.gradeLevel : this.audience === 'competitive' ? this.exam : 'Skill learning'; }
  get marksLabel(): string {
    if (this.audience === 'competitive' && this.exam === 'CUET UG') return 'Practice marking: +5 / -1';
    if (this.audience === 'competitive' && ['JEE Main','NEET'].includes(this.exam)) return 'Practice marking: +4 / -1';
    return 'Practice marking: +1 / 0';
  }
  get answeredCount(): number { return this.answers.filter(answer => answer !== null).length; }
  get accuracy(): number { return this.summary?.attempted ? Math.round((this.summary.correct / this.summary.attempted) * 100) : 0; }

  onAudienceChange(): void {
    if (this.audience === 'school') this.gradeLevel = 'Class 10';
    else if (this.audience === 'college') this.gradeLevel = 'Undergraduate - Year 1';
    else if (this.audience === 'skills') this.gradeLevel = 'Beginner';
    this.subject = this.subjectOptions[0];
  }
  onExamChange(): void { this.subject = this.subjectOptions[0]; }

  generate(): void {
    if (this.generating || this.topic.trim().length < 2 || !this.subject) return;
    this.generating = true; this.error = ''; this.stopTimer();
    this.http.post<any>(`${API_BASE_URL}/api/quizzes/generate`, {
      topic: this.topic.trim(), audience: this.audience, grade_level: this.gradeLevel,
      exam: this.audience === 'competitive' ? this.exam : '', subject: this.subject,
      language: this.language, difficulty: this.difficulty,
      question_count: this.questionCount, duration_minutes: this.durationMinutes
    }, { headers: { Authorization: `Bearer ${this.token}` } }).subscribe({
      next: response => {
        this.quizId = response.quiz.id; this.quizTopic = response.quiz.topic;
        this.questions = response.questions; this.quizMode = response.mode;
        this.settings = response.settings; this.answers = this.questions.map(() => null);
        this.results = []; this.summary = null; this.submitted = false; this.started = false;
        this.generating = false; this.remainingSeconds = this.durationMinutes * 60;
        this.loadRecent();
      },
      error: error => { this.generating = false; this.error = error?.error?.detail || 'Could not create this quiz. Please try again.'; }
    });
  }

  startQuiz(): void {
    if (!this.questions.length || this.started || this.submitted) return;
    this.started = true; this.startedAt = Date.now();
    this.remainingSeconds = this.settings?.duration_seconds ?? this.durationMinutes * 60;
    this.timer = setInterval(() => {
      this.remainingSeconds = Math.max(0, Math.ceil(((this.settings?.duration_seconds ?? this.durationMinutes * 60) * 1000 - (Date.now() - this.startedAt)) / 1000));
      if (this.remainingSeconds <= 0) this.submit(true);
    }, 250);
  }

  select(question: number, option: number): void {
    if (this.started && !this.submitted && !this.submitting) this.answers[question] = option;
  }

  submit(auto = false): void {
    if (!this.started || this.submitting || this.submitted || this.quizId === null) return;
    this.submitting = true; this.error = ''; this.stopTimer();
    const elapsed = Math.min(this.settings?.duration_seconds ?? this.durationMinutes * 60, Math.max(0, Math.floor((Date.now() - this.startedAt) / 1000)));
    this.http.post<any>(`${API_BASE_URL}/api/quizzes/${this.quizId}/submit`, {
      answers: this.answers, elapsed_seconds: elapsed
    }, { headers: { Authorization: `Bearer ${this.token}` } }).subscribe({
      next: response => {
        this.results = response.results; this.summary = response.summary;
        this.submitted = true; this.submitting = false; this.loadRecent();
      },
      error: error => {
        this.submitting = false; this.error = error?.error?.detail || 'Could not submit your answers. Please try again.';
        if (auto) this.error = 'Time is up. Submission failed; please submit once more.';
      }
    });
  }

  reset(): void {
    this.stopTimer(); this.questions = []; this.results = []; this.answers = [];
    this.quizId = null; this.settings = null; this.summary = null;
    this.submitted = false; this.started = false; this.error = ''; this.loadRecent();
  }

  formatTime(seconds: number): string {
    const safe = Math.max(0, seconds);
    return `${Math.floor(safe / 60).toString().padStart(2,'0')}:${(safe % 60).toString().padStart(2,'0')}`;
  }
  formatDate(value: string | null): string {
    if (!value) return 'Recently completed';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? 'Recently completed' : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }
  private stopTimer(): void { if (this.timer) { clearInterval(this.timer); this.timer = null; } }
  private loadRecent(): void {
    this.http.get<{items:RecentQuiz[]}>(`${API_BASE_URL}/api/quizzes/recent`, {
      headers: { Authorization: `Bearer ${this.token}` }
    }).subscribe({ next: response => this.recent = response.items ?? [], error: () => { this.recent = []; } });
  }
}
