'use client';

import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui';
import { RichTextContent } from '@/components/nights/RichTextContent';
import { cn } from '@/lib/utils';

const COLLAPSED_MAX_PX = 120;

interface SessionHistoryDescriptionCollapsibleProps {
  html: string;
  showMoreLabel: string;
  showLessLabel: string;
}

export function SessionHistoryDescriptionCollapsible({
  html,
  showMoreLabel,
  showLessLabel,
}: SessionHistoryDescriptionCollapsibleProps) {
  const [expanded, setExpanded] = useState(false);
  const [overflows, setOverflows] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setExpanded(false);
  }, [html]);

  useEffect(() => {
    if (expanded) return;
    const el = contentRef.current;
    if (!el) return;

    const plainLen = html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().length;
    const heuristicOverflow = plainLen > 280;

    const check = () => {
      setOverflows(el.scrollHeight > COLLAPSED_MAX_PX + 4 || heuristicOverflow);
    };

    check();
    if (typeof ResizeObserver === 'undefined') {
      return undefined;
    }
    const ro = new ResizeObserver(check);
    ro.observe(el);
    return () => ro.disconnect();
  }, [html, expanded]);

  return (
    <div>
      <div
        ref={contentRef}
        className={cn('relative', !expanded && overflows && 'max-h-[120px] overflow-hidden')}
      >
        <RichTextContent html={html} />
        {!expanded && overflows && (
          <div
            aria-hidden
            className="pointer-events-none absolute inset-x-0 bottom-0 h-12 bg-gradient-to-t from-white dark:from-ludis-card to-transparent"
          />
        )}
      </div>
      {overflows && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="mt-1 -ml-2 text-ludis-primary"
          onClick={() => setExpanded((v) => !v)}
        >
          {expanded ? showLessLabel : showMoreLabel}
        </Button>
      )}
    </div>
  );
}