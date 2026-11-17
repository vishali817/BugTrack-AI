import React, { ReactNode } from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '../../utils/cn';

export type AlertVariant = 'error' | 'warning' | 'info' | 'success';

export interface ErrorAlertProps {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  onDismiss?: () => void;
  className?: string;
}

export const ErrorAlert: React.FC<ErrorAlertProps> = ({
  variant = 'error',
  title,
  children,
  onDismiss,
  className,
}) => {
  const configs: Record<AlertVariant, { container: string; icon: ReactNode; titleColor: string }> = {
    error: {
      container: 'bg-red-50 border-red-200 text-red-700',
      icon: <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />,
      titleColor: 'text-red-800',
    },
    warning: {
      container: 'bg-amber-50 border-amber-200 text-amber-700',
      icon: <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />,
      titleColor: 'text-amber-800',
    },
    info: {
      container: 'bg-sky-50 border-sky-200 text-sky-700',
      icon: <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />,
      titleColor: 'text-sky-800',
    },
    success: {
      container: 'bg-emerald-50 border-emerald-200 text-emerald-700',
      icon: <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />,
      titleColor: 'text-emerald-800',
    },
  };

  const current = configs[variant];

  return (
    <div
      role="alert"
      className={cn(
        'flex items-start gap-3 p-3.5 sm:p-4 rounded-xl border text-xs sm:text-sm transition-all',
        current.container,
        className
      )}
    >
      {current.icon}
      <div className="flex-1">
        {title && <h5 className={cn('font-semibold mb-0.5', current.titleColor)}>{title}</h5>}
        <div>{children}</div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="p-1 rounded-lg hover:bg-black/5 opacity-70 hover:opacity-100 transition-opacity focus:outline-none"
        >
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
};
