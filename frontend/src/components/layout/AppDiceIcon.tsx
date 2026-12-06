import { getD20Faces } from '@/lib/branding/orgDiceColor';
import { cn } from '@/lib/utils';

/** Default organisation mark when no custom icon is uploaded. */
export function AppDiceIcon({
  className,
  seed,
}: {
  className?: string;
  /** Organisation id for a stable distinct colour; omit for platform blue. */
  seed?: string | null;
}) {
  const faces = getD20Faces(seed);
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 100 100"
      width={40}
      height={40}
      className={cn('h-10 w-10 shrink-0 text-slate-900 dark:text-slate-100', className)}
      aria-hidden
    >
      <g stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
        {faces.map((face) => (
          <polygon key={face.points} fill={face.fill} points={face.points} />
        ))}
      </g>
    </svg>
  );
}
