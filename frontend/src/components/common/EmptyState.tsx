import React, { ReactNode } from 'react';
import { FolderSearch } from 'lucide-react';
import { cn } from '../../utils/cn';

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  action,
  className,
}) => {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center text-center p-8 sm:p-12 border-2 border-dashed border-slate-200 rounded-2xl bg-white/50',
        className
      )}
    >
      <div className="p-3 bg-slate-100 rounded-2xl text-slate-500 mb-3.5 shadow-xs">
        {icon || <FolderSearch className="w-8 h-8 text-slate-400" />}
      </div>
      <h4 className="text-base font-semibold text-slate-800 tracking-tight">{title}</h4>
      {description && (
        <p className="text-xs sm:text-sm text-slate-500 max-w-sm mt-1 mb-5">{description}</p>
      )}
      {action && <div>{action}</div>}
    </div>
  );
};
