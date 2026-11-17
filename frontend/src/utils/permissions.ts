import { ProjectRole } from '../types/project';
import { IssueDetail, IssueListItem } from '../types/issue';

/**
 * Pure authorization and role-checking helpers aligned with backend security policies.
 */

export function isAdmin(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN';
}

export function isDeveloper(role: ProjectRole | null | undefined): boolean {
  return role === 'DEVELOPER';
}

export function isReporter(role: ProjectRole | null | undefined): boolean {
  return role === 'REPORTER';
}

export function isMember(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN' || role === 'DEVELOPER' || role === 'REPORTER';
}

export function canManageMembers(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN';
}

export function canDeleteProject(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN';
}

export function canUpdateProject(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN';
}

export function canCreateIssue(role: ProjectRole | null | undefined): boolean {
  return isMember(role);
}

/**
 * Aligns with CanModifyIssue backend policy:
 * - ADMIN and DEVELOPER can modify all permitted issue fields.
 * - REPORTER can only modify title and description of their own OPEN issues.
 */
export function canModifyIssue(
  role: ProjectRole | null | undefined,
  issue: IssueDetail | IssueListItem,
  currentUserId: string | null | undefined
): boolean {
  if (!role || !currentUserId) return false;
  if (role === 'ADMIN' || role === 'DEVELOPER') return true;
  if (role === 'REPORTER') {
    return issue.reporter.id === currentUserId && issue.status === 'OPEN';
  }
  return false;
}

/**
 * Only ADMIN and DEVELOPER may transition issue status.
 */
export function canTransitionStatus(role: ProjectRole | null | undefined): boolean {
  return role === 'ADMIN' || role === 'DEVELOPER';
}

/**
 * Author or project ADMIN may delete a comment.
 */
export function canDeleteComment(
  role: ProjectRole | null | undefined,
  commentAuthorId: string,
  currentUserId: string | null | undefined
): boolean {
  if (!currentUserId) return false;
  return role === 'ADMIN' || commentAuthorId === currentUserId;
}

/**
 * Only the author may edit a comment.
 */
export function canEditComment(
  commentAuthorId: string,
  currentUserId: string | null | undefined
): boolean {
  if (!currentUserId) return false;
  return commentAuthorId === currentUserId;
}

/**
 * Uploader or project ADMIN may delete an attachment.
 */
export function canDeleteAttachment(
  role: ProjectRole | null | undefined,
  uploaderId: string,
  currentUserId: string | null | undefined
): boolean {
  if (!currentUserId) return false;
  return role === 'ADMIN' || uploaderId === currentUserId;
}
