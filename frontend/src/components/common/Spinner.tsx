import React from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '../../utils/cn';

export interface SpinnerProps {
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  label?: string;
}

export const Spinner: React.FC<SpinnerProps> = ({ size = 'md', className, label }) => {
  const sizeMap = {
    sm: 'w-4 h-4',
    md: 'w-6 h-6',
    lg: 'w-8 h-8',
  };

  return (
    <div className={cn('inline-flex flex-col items-center justify-center gap-2', className)}>
      <Loader2 className={cn('animate-spin text-indigo-600', sizeMap[size])} />
      {label && <span className="text-xs text-slate-500 font-medium">{label}</span>}
    </div>
  );
};

export const LoadingOverlay: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => {
  return (
    <div className="absolute inset-0 z-40 bg-white/70 backdrop-blur-xs flex items-center justify-center rounded-xl">
      <Spinner size="md" label={label} />
    </div>
  );
};
