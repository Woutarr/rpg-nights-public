'use client';

import { MessageScheduleForm } from '@/components/messaging/MessageScheduleForm';

interface MessagingSettingsFormProps {
  organizationId: string;
}

/** @deprecated Use MessageScheduleForm */
export function MessagingSettingsForm({ organizationId }: MessagingSettingsFormProps) {
  return (
    <MessageScheduleForm organizationId={organizationId} messageType="OPEN_SEAT_DIGEST" />
  );
}