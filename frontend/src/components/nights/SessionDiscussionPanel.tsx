'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { nightsApi, SessionDiscussion } from '@/lib/api';
import { Button, Checkbox } from '@/components/ui';
import { UserAvatar } from '@/components/ui/UserAvatar';

interface SessionDiscussionPanelProps {
  nightTableId: string;
}

export function SessionDiscussionPanel({ nightTableId }: SessionDiscussionPanelProps) {
  const t = useTranslations('Nights');
  const [thread, setThread] = useState<SessionDiscussion | null>(null);
  const [body, setBody] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    const res = await nightsApi.getDiscussion(nightTableId);
    if (res.error) {
      setError(res.error.message);
      setThread(null);
      return;
    }
    setError(null);
    setThread(res.data);
  }, [nightTableId]);

  useEffect(() => {
    void load();
  }, [load]);

  const submit = async () => {
    if (!body.trim()) return;
    setSubmitting(true);
    const res = await nightsApi.postDiscussion(nightTableId, body.trim());
    setSubmitting(false);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    setBody('');
    await load();
  };

  const toggleMute = async (muted: boolean) => {
    const res = await nightsApi.setDiscussionMute(nightTableId, muted);
    if (res.data) setThread(res.data);
  };

  if (error && !thread) {
    return <p className="text-sm text-red-600 dark:text-red-400">{error}</p>;
  }
  if (!thread) {
    return <p className="text-sm text-slate-500">{t('discussionLoading')}</p>;
  }

  return (
    <div className="space-y-4">
      {thread.read_only && (
        <p className="text-sm text-slate-500 dark:text-slate-400">{t('discussionReadOnly')}</p>
      )}
      <ul className="space-y-3">
        {thread.posts.length === 0 ? (
          <li className="text-sm text-slate-500">{t('discussionEmpty')}</li>
        ) : (
          thread.posts.map((post) => (
            <li key={post.id} className="flex gap-3">
              <UserAvatar
                src={post.author_avatar_url}
                name={post.author_display_name}
                size={36}
              />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-slate-900 dark:text-white">
                  {post.author_display_name}
                </p>
                <p className="text-sm text-slate-700 dark:text-slate-200 whitespace-pre-wrap">
                  {post.body}
                </p>
              </div>
            </li>
          ))
        )}
      </ul>
      {thread.can_post && (
        <div className="space-y-2">
          <textarea
            className="w-full min-h-[96px] rounded-lg border px-3 py-2 text-sm dark:bg-slate-900 dark:border-slate-700"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder={t('discussionPlaceholder')}
            maxLength={4000}
          />
          <Button type="button" onClick={() => void submit()} disabled={submitting}>
            {t('discussionPost')}
          </Button>
        </div>
      )}
      <Checkbox
        label={t('discussionEmailOptIn')}
        checked={!thread.discussion_email_muted}
        onChange={(e) => void toggleMute(!e.target.checked)}
      />
    </div>
  );
}