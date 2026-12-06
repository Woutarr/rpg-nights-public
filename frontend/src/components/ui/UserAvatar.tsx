'use client';

import { cn } from '@/lib/utils';

interface UserAvatarProps {
  src?: string | null;
  name?: string | null;
  size?: number;
  className?: string;
}

function initials(name?: string | null): string {
  const base = (name || '?').trim();
  const parts = base.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return base.slice(0, 2).toUpperCase();
}

export function UserAvatar({ src, name, size = 32, className }: UserAvatarProps) {
  const dim = `${size}px`;
  if (src) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={src}
        alt={name || ''}
        width={size}
        height={size}
        className={cn('rounded-full object-cover shrink-0', className)}
        style={{ width: dim, height: dim }}
      />
    );
  }
  return (
    <span
      className={cn(
        'inline-flex items-center justify-center rounded-full shrink-0 font-medium text-xs',
        'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-100',
        className
      )}
      style={{ width: dim, height: dim }}
      aria-hidden
    >
      {initials(name)}
    </span>
  );
}