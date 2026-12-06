'use client';

import { useTranslations } from 'next-intl';
import { Button, Modal } from '@/components/ui';
import type {
  SeriesOverlapSessionPreview,
  SeriesScheduleConflict,
} from '@/lib/nights/seriesScheduleConflict';

type ConfirmAction = 'close_own' | 'close_other';

export type SeriesScheduleOverlapModalProps = {
  isOpen: boolean;
  conflicts: SeriesScheduleConflict[];
  step: 'warn' | 'confirm';
  confirmAction: ConfirmAction | null;
  otherSeriesName: string;
  sessionsToCancel: SeriesOverlapSessionPreview[];
  isSubmitting?: boolean;
  onClose: () => void;
  onChangeSchedule: () => void;
  onChooseCloseOwn: (otherSeriesId: string, otherSeriesName: string) => void;
  onChooseCloseOther: (otherSeriesId: string, otherSeriesName: string) => void;
  onConfirm: () => void;
  onBack: () => void;
};

export function SeriesScheduleOverlapModal({
  isOpen,
  conflicts,
  step,
  confirmAction,
  otherSeriesName,
  sessionsToCancel,
  isSubmitting,
  onClose,
  onChangeSchedule,
  onChooseCloseOwn,
  onChooseCloseOther,
  onConfirm,
  onBack,
}: SeriesScheduleOverlapModalProps) {
  const t = useTranslations('Nights');
  const tCommon = useTranslations('Common');

  if (!isOpen || conflicts.length === 0) {
    return null;
  }

  const primary = conflicts[0];
  const otherId = primary.other_series_id ?? '';
  const otherName = primary.other_series_name ?? otherSeriesName;

  if (step === 'confirm') {
    return (
      <Modal
        isOpen
        onClose={onClose}
        title={t('seriesOverlapConfirmTitle')}
        footer={
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onBack} disabled={isSubmitting}>
              {tCommon('back')}
            </Button>
            <Button type="button" variant="ghost" onClick={onClose} disabled={isSubmitting}>
              {tCommon('cancel')}
            </Button>
            <Button type="button" onClick={onConfirm} isLoading={isSubmitting}>
              {t('seriesOverlapConfirmButton')}
            </Button>
          </div>
        }
      >
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {confirmAction === 'close_other'
            ? t('seriesOverlapConfirmCloseOther', { name: otherName })
            : t('seriesOverlapConfirmCloseOwn')}
        </p>
        <p className="mt-3 text-sm font-medium text-slate-800 dark:text-slate-200">
          {t('seriesOverlapSessionsCancelledWarning')}
        </p>
        {sessionsToCancel.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
            {t('seriesOverlapNoSessionsListed')}
          </p>
        ) : (
          <ul className="mt-2 list-disc pl-5 text-sm text-slate-700 dark:text-slate-200 space-y-1">
            {sessionsToCancel.map((s) => (
              <li key={s.night_table_id}>
                {s.title}
              </li>
            ))}
          </ul>
        )}
      </Modal>
    );
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      title={t('seriesOverlapTitle')}
      footer={
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="ghost" onClick={onChangeSchedule}>
            {t('seriesOverlapChangeSchedule')}
          </Button>
          <Button type="button" variant="secondary" onClick={onClose}>
            {tCommon('cancel')}
          </Button>
        </div>
      }
    >
      <p className="text-sm text-slate-600 dark:text-slate-300">{t('seriesOverlapIntro')}</p>
      {conflicts.map((c) => (
        <div
          key={c.other_series_id ?? c.series_id}
          className="mt-4 rounded-lg border border-amber-200 dark:border-amber-900/50 bg-amber-50/50 dark:bg-amber-950/20 p-3 space-y-2"
        >
          <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
            {t('seriesOverlapWith', {
              name: c.other_series_name ?? c.series_name ?? '',
            })}
          </p>
          <div className="text-sm text-slate-600 dark:text-slate-300">
            <span className="font-medium">{t('seriesOverlapSharedSpots')}:</span>
            <ul className="list-disc pl-5 mt-1">
              {c.shared_spots.map((spot) => (
                <li key={spot.label}>{spot.label}</li>
              ))}
            </ul>
          </div>
          {c.colliding_dates.length > 0 ? (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('seriesOverlapDates', { dates: c.colliding_dates.join(', ') })}
            </p>
          ) : null}
          <div className="flex flex-col gap-2 pt-2 sm:flex-row sm:flex-wrap">
            {c.other_series_id ? (
              <>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() =>
                    onChooseCloseOwn(c.other_series_id!, c.other_series_name ?? '')
                  }
                >
                  {t('seriesOverlapCloseOwn')}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() =>
                    onChooseCloseOther(c.other_series_id!, c.other_series_name ?? '')
                  }
                >
                  {t('seriesOverlapCloseOther', { name: c.other_series_name ?? '' })}
                </Button>
              </>
            ) : null}
          </div>
        </div>
      ))}
    </Modal>
  );
}