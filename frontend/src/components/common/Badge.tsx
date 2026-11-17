import React, { HTMLAttributes } from 'react';
import { cn } from '../../utils/cn';
import { IssueStatus, IssuePriority, IssueSeverity } from '../../types/issue';
import { ProjectRole } from '../../types/project';

export type BadgeVariant = 'default' | 'primary' | 'success' | 'warning' | 'danger' | 'info';

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  withDot?: boolean;
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = 'default',
  withDot = false,
  children,
  ...props
}) => {
  const variants: Record<BadgeVariant, { badge: string; dot: string }> = {
    default: {
      badge: 'bg-slate-100 text-slate-700 border-slate-200',
      dot: 'bg-slate-500',
    },
    primary: {
      badge: 'bg-indigo-50 text-indigo-700 border-indigo-200',
      dot: 'bg-indigo-600',
    },
    success: {
      badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      dot: 'bg-emerald-500',
    },
    warning: {
      badge: 'bg-amber-50 text-amber-700 border-amber-200',
      dot: 'bg-amber-500',
    },
    danger: {
      badge: 'bg-red-50 text-red-700 border-red-200',
      dot: 'bg-red-500',
    },
    info: {
      badge: 'bg-sky-50 text-sky-700 border-sky-200',
      dot: 'bg-sky-500',
    },
  };

  const selected = variants[variant] || variants.default;

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border select-none',
        selected.badge,
        className
      )}
      {...props}
    >
      {withDot && <span className={cn('w-1.5 h-1.5 rounded-full shrink-0', selected.dot)} />}
      <span>{children}</span>
    </span>
  );
};

export const StatusBadge: React.FC<{ status: IssueStatus; className?: string }> = ({
  status,
  className,
}) => {
  const map: Record<IssueStatus, { variant: BadgeVariant; label: string }> = {
    OPEN: { variant: 'info', label: 'Open' },
    IN_PROGRESS: { variant: 'warning', label: 'In Progress' },
    RESOLVED: { variant: 'success', label: 'Resolved' },
    CLOSED: { variant: 'default', label: 'Closed' },
  };

  const config = map[status] || { variant: 'default', label: status };
  return (
    <Badge variant={config.variant} withDot className={className}>
      {config.label}
    </Badge>
  );
};

export const PriorityBadge: React.FC<{ priority: IssuePriority; className?: string }> = ({
  priority,
  className,
}) => {
  const map: Record<IssuePriority, { variant: BadgeVariant; label: string }> = {
    LOW: { variant: 'success', label: 'Low' },
    MEDIUM: { variant: 'info', label: 'Medium' },
    HIGH: { variant: 'warning', label: 'High' },
    CRITICAL: { variant: 'danger', label: 'Critical' },
  };

  const config = map[priority] || { variant: 'default', label: priority };
  return (
    <Badge variant={config.variant} withDot className={className}>
      {config.label}
    </Badge>
  );
};

export const SeverityBadge: React.FC<{ severity: IssueSeverity; className?: string }> = ({
  severity,
  className,
}) => {
  const map: Record<IssueSeverity, { variant: BadgeVariant; label: string }> = {
    MINOR: { variant: 'success', label: 'Minor' },
    MODERATE: { variant: 'warning', label: 'Moderate' },
    MAJOR: { variant: 'warning', label: 'Major' },
    CRITICAL: { variant: 'danger', label: 'Critical' },
  };

  const config = map[severity] || { variant: 'default', label: severity };
  return (
    <Badge variant={config.variant} className={className}>
      {config.label}
    </Badge>
  );
};

export const RoleBadge: React.FC<{ role: ProjectRole | null | undefined; className?: string }> = ({
  role,
  className,
}) => {
  if (!role) return null;

  const map: Record<ProjectRole, { variant: BadgeVariant; label: string }> = {
    ADMIN: { variant: 'primary', label: 'Admin' },
    DEVELOPER: { variant: 'info', label: 'Developer' },
    REPORTER: { variant: 'default', label: 'Reporter' },
  };

  const config = map[role] || { variant: 'default', label: role };
  return (
    <Badge variant={config.variant} className={className}>
      {config.label}
    </Badge>
  );
};
