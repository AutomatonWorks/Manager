/* The dashboard login (the server's /api/auth routes). The session itself is an HttpOnly cookie the server sets,
   so the page never holds a token. */

import { request } from './api';

export interface AuthState {
  setupRequired: boolean;
  loggedIn: boolean;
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

export async function setupPassword(password: string): Promise<void> {
  await send('POST', '/api/auth/setup', { password });
}

export async function login(password: string): Promise<void> {
  await send('POST', '/api/auth/login', { password });
}

export async function logout(): Promise<void> {
  await send('POST', '/api/auth/logout', {});
}

export async function changePassword(current: string, password: string): Promise<void> {
  await send('PUT', '/api/auth/password', { current, password });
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
