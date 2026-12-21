/* The dashboard login (the server's /api/auth routes). The session itself is an HttpOnly cookie the server sets,
   so the page never holds a token. */

import { request } from '../api';

export interface AuthState {
  setupRequired: boolean;
  loggedIn: boolean;
  /** the logged-in user's, null when logged out */
  email: string | null;
}

export const MIN_PASSWORD_LENGTH = 8;

function send(method: string, path: string, body: Record<string, string>): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function fetchAuthState(): Promise<AuthState> {
  return request<AuthState>('/api/auth');
}

export async function setupPassword(email: string, password: string): Promise<void> {
  await send('POST', '/api/auth/setup', { email, password });
}

export async function login(email: string, password: string): Promise<void> {
  await send('POST', '/api/auth/login', { email, password });
}

export async function logout(): Promise<void> {
  await send('POST', '/api/auth/logout', {});
}

export async function changePassword(current: string, password: string): Promise<void> {
  await send('PUT', '/api/auth/password', { current, password });
}

/** The server's email check (auth.UserStore), so a typo shows before anything is sent; '' when it looks right. */
export function emailProblem(email: string): string {
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()) ? '' : 'Enter an email address.';
}

/** What is wrong with a new password before it goes to the server; '' when nothing is. */
export function newPasswordProblem(password: string, confirm: string): string {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `The password needs at least ${MIN_PASSWORD_LENGTH} characters.`;
  }
  if (password !== confirm) {
    return "The passwords don't match.";
  }
  return '';
}
