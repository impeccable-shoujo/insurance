import type { AuthSession, BackendUser, UserSummary } from './types';

export function normalizeSession(source: BackendUser): AuthSession {
  const user: UserSummary = {
    id: source.id,
    username: source.username,
    email: source.email,
    displayName: source.display_name ?? null,
  };
  return { user };
}
