'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { nightsApi, SessionDiscussion, SessionDiscussionPost } from '@/lib/api';
import { Button, Checkbox } from '@/components/ui';
import { UserAvatar } from '@/components/ui/UserAvatar';
import { useAuth } from '@/contexts/AuthContext';
import { cn, formatTime } from '@/lib/utils';

interface SessionDiscussionPanelProps {
  nightTableId: string;
}

function DiscussionBubble({
  post,
  isOwn,
  locale,
}: {
  post: SessionDiscussionPost;
  isOwn: boolean;
  locale: string;
}) {
  const time = formatTime(post.created_at, locale);

  if (isOwn) {
    return (
      <li
        className="flex justify-end"
        data-testid="discussion-message-own"
      >
        <div className="max-w-[min(85%,28rem)]">
          <div className="rounded-2xl rounded-br-md bg-primary px-3 py-2 text-sm text-white whitespace-pre-wrap shadow-sm">
            {post.body}
          </div>
          <p className="mt-1 text-right text-xs text-slate-500 dark:text-slate-400">{time}</p>
        </div>
      </li>
    );
  }

  return (
    <li
      className="flex gap-2 justify-start"
      data-testid="discussion-message-other"
    >
      <UserAvatar
        src={post.author_avatar_url}
        name={post.author_display_name}
        size={32}
        className="mt-0.5 shrink-0"
      />
      <div className="min-w-0 max-w-[min(85%,28rem)]">
        <p className="mb-0.5 text-xs font-medium text-slate-600 dark:text-slate-300">
          {post.author_display_name}
        </p>
        <div className="rounded-2xl rounded-bl-md bg-slate-100 px-3 py-2 text-sm text-slate-900 dark:bg-slate-800 dark:text-slate-100 whitespace-pre-wrap shadow-sm">
          {post.body}
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{time}</p>
      </div>
    </li>
  );
}

export function SessionDiscussionPanel({ nightTableId }: SessionDiscussionPanelProps) {
  const t = useTranslations('Nights');
  const locale = useLocale();
  const { user } = useAuth();
  const [thread, setThread] = useState<SessionDiscussion | null>(null);
  const [body, setBody] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [muteError, setMuteError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, []);

  const load = useCallback(async () => {
    const res = await nightsApi.getDiscussion(nightTableId);
    if (res.error) {
      setLoadError(res.error.message);
      setThread(null);
      return;
    }
    setLoadError(null);
    setThread(res.data);
  }, [nightTableId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (thread?.posts.length) {
      scrollToBottom();
    }
  }, [thread?.posts.length, scrollToBottom]);

  const submit = async () => {
    if (!body.trim()) return;
    setSubmitting(true);
    setActionError(null);
    const res = await nightsApi.postDiscussion(nightTableId, body.trim());
    setSubmitting(false);
    if (res.error) {
      setActionError(res.error.message);
      return;
    }
    setBody('');
    await load();
    requestAnimationFrame(() => scrollToBottom());
  };

  const toggleMute = async (muted: boolean) => {
    setMuteError(null);
    const res = await nightsApi.setDiscussionMute(nightTableId, muted);
    if (res.error) {
      setMuteError(res.error.message);
      return;
    }
    if (res.data) setThread(res.data);
  };

  const handleComposerKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== 'Enter' || e.shiftKey) return;
    e.preventDefault();
    void submit();
  };

  if (loadError && !thread) {
    return <p className="text-sm text-red-600 dark:text-red-400">{loadError}</p>;
  }
  if (!thread) {
    return <p className="text-sm text-slate-500">{t('discussionLoading')}</p>;
  }

  const emailOptIn = (
    <Checkbox
      id={`discussion-email-${nightTableId}`}
      label={t('discussionEmailOptIn')}
      checked={!thread.discussion_email_muted}
      onChange={(e) => void toggleMute(!e.target.checked)}
      title={t('discussionEmailOptInHint')}
      className="h-3.5 w-3.5"
    />
  );

  return (
    <div className="flex flex-col gap-3">
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50/50 dark:border-slate-700 dark:bg-slate-900/40">
        <div
          data-testid="discussion-chat-header"
          className="flex flex-wrap items-start justify-end gap-x-3 gap-y-2 border-b border-slate-200 px-3 py-2 dark:border-slate-700"
        >
          {thread.read_only && (
            <p className="mr-auto text-sm text-slate-500 dark:text-slate-400">
              {t('discussionReadOnly')}
            </p>
          )}
          <div className="ml-auto shrink-0 max-w-full [&_label]:text-xs [&_.ml-3]:ml-2">
            {emailOptIn}
          </div>
        </div>
        {muteError && (
          <p className="px-3 pt-2 text-right text-sm text-red-600 dark:text-red-400" role="alert">
            {muteError}
          </p>
        )}
        <div
          ref={scrollRef}
          className="max-h-96 overflow-y-auto p-3"
          aria-label={t('discussionTab')}
        >
        <ul className="space-y-3">
          {thread.posts.length === 0 ? (
            <li className="py-8 text-center text-sm text-slate-500">{t('discussionEmpty')}</li>
          ) : (
            thread.posts.map((post) => (
              <DiscussionBubble
                key={post.id}
                post={post}
                isOwn={user?.id === post.author_user_id}
                locale={locale}
              />
            ))
          )}
        </ul>
        </div>
      </div>

      {thread.can_post && (
        <div className="space-y-2">
          <div className="flex gap-2 items-end">
            <textarea
              className={cn(
                'min-h-[44px] max-h-40 flex-1 resize-y rounded-2xl border px-3 py-2 text-sm',
                'dark:bg-slate-900 dark:border-slate-700'
              )}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              onKeyDown={handleComposerKeyDown}
              placeholder={t('discussionPlaceholder')}
              maxLength={4000}
              rows={1}
              aria-label={t('discussionPlaceholder')}
            />
            <Button
              type="button"
              onClick={() => void submit()}
              disabled={submitting || !body.trim()}
              className="shrink-0 rounded-full px-4"
            >
              {t('discussionSend')}
            </Button>
          </div>
          {actionError && (
            <p className="text-sm text-red-600 dark:text-red-400" role="alert">
              {actionError}
            </p>
          )}
        </div>
      )}
    </div>
  );
}