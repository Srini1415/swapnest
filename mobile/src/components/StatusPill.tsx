import type { SwapStatus } from '@/lib/types';

import { Chip, type IconName } from './ui';

const MAP: Record<SwapStatus, { label: string; tone: 'gold' | 'mint' | 'gray' | 'red' | 'orange'; icon: IconName }> = {
  pending: { label: 'Pending', tone: 'gold', icon: 'time-outline' },
  chain_proposed: { label: 'Awaiting chain', tone: 'gold', icon: 'git-network-outline' },
  accepted: { label: 'Confirmed', tone: 'mint', icon: 'checkmark-circle-outline' },
  declined: { label: 'Declined', tone: 'red', icon: 'close-circle-outline' },
  cancelled: { label: 'Cancelled', tone: 'gray', icon: 'ban-outline' },
  completed: { label: 'Completed', tone: 'orange', icon: 'ribbon-outline' },
};

export function StatusPill({ status, live }: { status: SwapStatus; live?: boolean }) {
  const m = MAP[status];
  if (live) return <Chip tone="orange" icon="home" label="Staying now" />;
  return <Chip tone={m.tone} icon={m.icon} label={m.label} />;
}
