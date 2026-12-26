import { Component, OnInit, OnDestroy, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink, ActivatedRoute } from '@angular/router';
import { API_BASE_URL } from './api';

interface TutorHistoryItem {
  id: number;
  question: string;
  answer: string;
  language: string;
  mode: string;
  created_at: string;
}
interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  mode?: string;
  language?: string;
  translation?: string;
  translationLanguage?: string;
  translating?: boolean;
}

@Component({
  standalone: true,
  imports: [FormsModule, RouterLink],
  styles: [`
    .tutor-wrap{width:min(920px,calc(100% - 48px));margin:0 auto;padding:36px 0 80px}
    .tutor-intro{margin-bottom:22px}
    .back{display:inline-flex;margin-bottom:20px;color:var(--muted);font-size:12px;text-decoration:none}
    .tutor-intro h1{margin:8px 0;font-size:clamp(31px,4vw,44px)}
    .tutor-intro p{margin:0;font-size:13px}
    .chat-shell{border:1px solid var(--border);border-radius:14px;background:var(--surface);overflow:hidden;box-shadow:var(--shadow)}
    .chat-head{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:16px 19px;border-bottom:1px solid var(--border)}
    .tutor-brand{display:flex;align-items:center;gap:10px;font-size:13px;font-weight:750}
    .tutor-mark{display:grid;place-items:center;width:31px;height:31px;border-radius:9px;background:var(--brand);color:#fff;font-weight:800}
    .tutor-status{display:flex;align-items:center;gap:7px;color:var(--muted);font-size:10px}
    .tutor-status span{width:6px;height:6px;border-radius:50%;background:#45a477}
    .messages{display:flex;flex-direction:column;gap:18px;min-height:390px;max-height:590px;overflow:auto;padding:24px 22px;background:var(--bg)}
    .message{display:flex;align-items:flex-start;gap:10px;max-width:88%}
    .message.user{align-self:flex-end;flex-direction:row-reverse}
    .avatar{display:grid;place-items:center;flex:0 0 28px;width:28px;height:28px;border-radius:9px;background:var(--brand);color:#fff;font-size:11px;font-weight:800}
    .user .avatar{background:var(--surface-soft);color:var(--text)}
    .bubble{padding:12px 14px;border:1px solid var(--border);border-radius:3px 12px 12px 12px;background:var(--surface);color:var(--text);font-size:13px;line-height:1.8;white-space:pre-wrap;overflow-wrap:anywhere}
    .user .bubble{border-radius:12px 3px 12px 12px;background:var(--brand-soft)}
    .message-meta{display:block;margin-top:7px;color:var(--muted);font-size:9px}
    .welcome-message{color:var(--muted);font-size:12px;line-height:1.8}
    .error{margin:0;padding:12px 18px;background:color-mix(in srgb,var(--danger) 7%,var(--surface));color:var(--danger);font-size:12px}
    .typing{display:flex;align-items:center;gap:9px;color:var(--muted);font-size:11px}
    .typing-dots{display:flex;gap:3px}.typing-dots i{width:5px;height:5px;border-radius:50%;background:var(--brand);animation:typing 1s infinite alternate}.typing-dots i:nth-child(2){animation-delay:.2s}.typing-dots i:nth-child(3){animation-delay:.4s}
    @keyframes typing{to{opacity:.25;transform:translateY(-3px)}}
    .composer{padding:15px;border-top:1px solid var(--border);background:var(--surface)}
    .composer textarea{display:block;width:100%;min-height:72px;max-height:160px;resize:vertical;padding:12px;border:1px solid var(--border);border-radius:9px;background:var(--bg);color:var(--text);font-size:13px;line-height:1.6}
    .composer-bottom{display:flex;align-items:center;gap:12px;margin-top:11px}
    .composer-bottom label{color:var(--muted);font-size:10px}
    .composer-bottom select{padding:8px 10px;border:1px solid var(--border);border-radius:8px;background:var(--bg);color:var(--text);font-size:11px}
    .counter{margin-left:auto;color:var(--muted);font-size:10px}
    .send{min-height:38px;padding:0 15px;font-size:11px}
    .send:disabled{opacity:.5;cursor:not-allowed}
    .voice-btn,.listen-btn{padding:8px 11px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:10px;font-weight:700;cursor:pointer}
    .voice-btn.active{border-color:var(--danger);color:var(--danger)}
    .listen-btn{display:inline-flex;margin-top:9px;color:var(--brand)}
    .message-tools{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
    .translate-btn{padding:8px 11px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:10px;font-weight:700;cursor:pointer}
    .translated-block{margin-top:10px;padding:10px 11px;border-left:2px solid var(--brand);border-radius:0 8px 8px 0;background:var(--brand-soft);font-size:12px;line-height:1.7;white-space:pre-wrap}
    .translated-block small{display:block;margin-bottom:4px;color:var(--muted);font-size:9px;font-weight:800}
    .voice-btn:disabled,.listen-btn:disabled,.translate-btn:disabled{opacity:.45;cursor:not-allowed}
    .below-note{margin:12px 2px;color:var(--muted);font-size:10px}
    @media(max-width:560px){.tutor-wrap{width:calc(100% - 28px);padding-top:25px}.messages{padding:17px 12px;min-height:350px}.message{max-width:96%}.composer-bottom{flex-wrap:wrap}.counter{margin-left:auto}}
  `],
  template: `
    <section class="tutor-wrap">
      <header class="tutor-intro">
        <a routerLink="/learn" class="back">&#8592; Back to dashboard</a>
        <span class="eyebrow">YOUR PERSONAL LEARNING COMPANION</span>
        <h1>What are you curious about?</h1>
        <p>Ask a question. We'll work through it one clear step at a time.</p>
      </header>

      <section class="chat-shell" aria-label="Saarthi AI Tutor">
        <div class="chat-head">
          <div class="tutor-brand"><span class="tutor-mark">S</span><span>Saarthi AI Tutor</span></div>
          <span class="tutor-status"><span></span> Learning mode</span>
        </div>
        <div class="messages" #messageList>
          @if (!messages.length) {
            <p class="welcome-message">Namaste! I'm your learning companion. You can ask me to explain a concept, solve a problem or compare two ideas. What shall we learn?</p>
          }
          @for (message of messages; track $index) {
            <article class="message" [class.user]="message.role === 'user'">
              <span class="avatar">{{ message.role === 'user' ? 'You' : 'S' }}</span>
              <div class="bubble">{{ message.content }}@if (message.mode) { <small class="message-meta">{{ message.mode === 'sarvam' ? 'Sarvam AI · 105B' : 'Development preview' }}</small> }@if (message.role === 'assistant') { <div class="message-tools"><button type="button" class="translate-btn" (click)="translate(message)" [disabled]="message.translating">{{ message.translating ? 'Translating...' : 'Translate to ' + translationLanguage }}</button><button type="button" class="listen-btn" (click)="speak(message)" [disabled]="speaking"> {{ speaking ? 'Playing audio...' : '▶ Listen' }} </button></div> }@if (message.translation) { <div class="translated-block"><small>Mayura · {{ message.translationLanguage }}</small>{{ message.translation }}</div> }</div>
            </article>
          }
          @if (loading) {
            <div class="typing"><span class="avatar">S</span><span class="typing-dots"><i></i><i></i><i></i></span> Thinking through your question...</div>
          }
        </div>
        @if (error) { <p class="error" role="alert">{{ error }}</p> }
        <form class="composer" (ngSubmit)="send()">
          <label for="tutor-question" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Your question</label>
          <textarea id="tutor-question" name="question" [(ngModel)]="question" rows="2" maxlength="2000" placeholder="Ask anything you want to understand..." (keydown.enter)="onEnter($event)"></textarea>
          <div class="composer-bottom">
            <label for="tutor-language">Answer in</label>
            <select id="tutor-language" name="language" [(ngModel)]="language">
              <option>English</option><option>Hindi</option><option>Bengali</option><option>Tamil</option><option>Telugu</option><option>Marathi</option>
            </select>
            <label for="translation-language">Translate to</label>
            <select id="translation-language" name="translationLanguage" [(ngModel)]="translationLanguage">
              <option>Hindi</option><option>English</option><option>Bengali</option><option>Tamil</option><option>Telugu</option><option>Marathi</option>
            </select>
            <button type="button" class="voice-btn" [class.active]="recording" (click)="recording ? stopRecording() : startRecording()" [disabled]="transcribing">{{ recording ? 'Stop recording · ' + recordingSeconds + 's' : transcribing ? 'Transcribing...' : '🎙 Ask by voice' }}</button>
            <span class="counter">{{ question.length }}/2000</span>
            <button class="button send" type="submit" [disabled]="loading || question.trim().length < 2">{{ loading ? 'Thinking...' : 'Ask Saarthi &#8594;' }}</button>
          </div>
        </form>
      </section>
      <p class="below-note">Your recent questions are saved to your Saarthi AI account. Voice input and spoken answers will follow with Saaras and Bulbul.</p>
    </section>
  `
})
export class TutorPage implements OnInit, OnDestroy {
  private http = inject(HttpClient);
  private route = inject(ActivatedRoute);
  private readonly token = sessionStorage.getItem('saarthi_access_token') ?? '';
  messages: ChatMessage[] = [];
  question = '';
  language = 'English';
  translationLanguage = 'Hindi';
  loading = false;
  error = '';
  recording = false;
  transcribing = false;
  recordingSeconds = 0;
  speaking = false;
  private recorder?: MediaRecorder;
  private recordingStream?: MediaStream;
  private recordingChunks: BlobPart[] = [];
  private recordingTimer?: number;
  private recordingTimeout?: number;
  private activeAudio?: HTMLAudioElement;

  ngOnInit(): void {
    const topic = this.route.snapshot.queryParamMap.get('topic');
    if (topic) this.question = `Help me start learning ${topic}. Give me a simple introduction and one example.`;
    this.http.get<{items: TutorHistoryItem[]}>(`${API_BASE_URL}/api/tutor/history`, {
      headers: { Authorization: `Bearer ${this.token}` }
    }).subscribe({
      next: result => {
        this.messages = (result.items ?? []).slice().reverse().flatMap(item => [
          { role: 'user' as const, content: item.question },
          { role: 'assistant' as const, content: item.answer, mode: item.mode, language: item.language }
        ]);
      },
      error: () => { this.error = 'Your saved conversation could not be loaded. You can still start a new question.'; }
    });
  }

  send(): void {
    const text = this.question.trim();
    if (text.length < 2 || this.loading) return;
    const answerLanguage = this.language;
    this.messages = [...this.messages, { role: 'user', content: text }];
    this.question = '';
    this.error = '';
    this.loading = true;
    this.http.post<{answer: string; mode: string}>(`${API_BASE_URL}/api/tutor/chat`, {
      message: text, language: this.language
    }, { headers: { Authorization: `Bearer ${this.token}` } }).subscribe({
      next: result => {
        this.messages = [...this.messages, { role: 'assistant', content: result.answer, mode: result.mode, language: answerLanguage }];
        this.loading = false;
      },
      error: error => {
        this.error = error?.error?.detail || 'Could not reach the learning service. Please try again.';
        this.messages = this.messages.filter((item, index) => !(item.role === 'user' && index === this.messages.length - 1));
        this.loading = false;
      }
    });
  }

  onEnter(event: Event): void {
    const keyboard = event as KeyboardEvent;
    if (!keyboard.shiftKey) { keyboard.preventDefault(); this.send(); }
  }

  async startRecording(): Promise<void> {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      this.error = 'Voice recording is not supported in this browser.';
      return;
    }
    this.error = '';
    try {
      this.recordingStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : 'audio/webm';
      this.recorder = new MediaRecorder(this.recordingStream, { mimeType });
      this.recordingChunks = [];
      this.recorder.ondataavailable = event => {
        if (event.data.size > 0) this.recordingChunks.push(event.data);
      };
      this.recorder.onstop = () => {
        const blob = new Blob(this.recordingChunks, { type: this.recorder?.mimeType || 'audio/webm' });
        this.recordingStream?.getTracks().forEach(track => track.stop());
        this.recordingStream = undefined;
        if (blob.size) this.transcribe(blob);
      };
      this.recorder.start();
      this.recording = true;
      this.recordingSeconds = 0;
      this.recordingTimer = window.setInterval(() => this.recordingSeconds++, 1000);
      this.recordingTimeout = window.setTimeout(() => this.stopRecording(), 30000);
    } catch {
      this.recordingStream?.getTracks().forEach(track => track.stop());
      this.recordingStream = undefined;
      this.error = 'Microphone access was blocked. Allow microphone permission and try again.';
    }
  }

  stopRecording(): void {
    if (this.recordingTimer !== undefined) window.clearInterval(this.recordingTimer);
    if (this.recordingTimeout !== undefined) window.clearTimeout(this.recordingTimeout);
    this.recordingTimer = undefined;
    this.recordingTimeout = undefined;
    if (this.recorder && this.recorder.state !== 'inactive') this.recorder.stop();
    this.recording = false;
  }

  private transcribe(blob: Blob): void {
    this.transcribing = true;
    this.error = '';
    this.http.post<{ transcript: string }>(
      `${API_BASE_URL}/api/tutor/voice/transcribe?language=${encodeURIComponent(this.language)}`,
      blob,
      { headers: { Authorization: `Bearer ${this.token}`, 'Content-Type': blob.type || 'audio/webm' } }
    ).subscribe({
      next: result => {
        this.question = result.transcript;
        this.transcribing = false;
      },
      error: error => {
        this.error = error?.error?.detail || 'Voice transcription failed. Please try again.';
        this.transcribing = false;
      }
    });
  }

  translate(message: ChatMessage): void {
    if (message.translating || message.role !== 'assistant') return;
    message.translating = true;
    this.error = '';
    const target = this.translationLanguage;
    this.http.post<{ translated_text: string }>(
      `${API_BASE_URL}/api/tutor/translate`,
      { text: message.content.slice(0, 2500), target_language: target },
      { headers: { Authorization: `Bearer ${this.token}` } }
    ).subscribe({
      next: result => {
        message.translation = result.translated_text;
        message.translationLanguage = target;
        message.translating = false;
      },
      error: error => {
        message.translating = false;
        this.error = error?.error?.detail || 'Could not translate this explanation.';
      }
    });
  }

  speak(message: ChatMessage): void {
    if (this.speaking || message.role !== 'assistant') return;
    this.error = '';
    this.http.post<{ audio_base64: string; mime_type: string }>(
      `${API_BASE_URL}/api/tutor/voice/speak`,
      { text: message.content.slice(0, 2500), language: message.language || this.language },
      { headers: { Authorization: `Bearer ${this.token}` } }
    ).subscribe({
      next: result => {
        const audio = new Audio(`data:${result.mime_type};base64,${result.audio_base64}`);
        this.activeAudio = audio;
        this.speaking = true;
        audio.onended = () => { this.speaking = false; this.activeAudio = undefined; };
        audio.onerror = () => { this.speaking = false; this.activeAudio = undefined; this.error = 'Could not play the generated audio.'; };
        audio.play().catch(() => {
          this.speaking = false;
          this.activeAudio = undefined;
          this.error = 'Audio playback was blocked by the browser.';
        });
      },
      error: error => { this.error = error?.error?.detail || 'Could not generate a spoken answer.'; }
    });
  }

  ngOnDestroy(): void {
    if (this.recordingTimer !== undefined) window.clearInterval(this.recordingTimer);
    if (this.recordingTimeout !== undefined) window.clearTimeout(this.recordingTimeout);
    this.recordingTimer = undefined;
    this.recordingTimeout = undefined;
    if (this.recorder && this.recorder.state !== 'inactive') {
      this.recorder.onstop = null;
      this.recorder.stop();
    }
    this.recordingStream?.getTracks().forEach(track => track.stop());
    this.recordingStream = undefined;
    this.activeAudio?.pause();
    this.activeAudio = undefined;
  }
}
