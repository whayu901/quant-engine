'use client';

import { useEffect, useState } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import {
  useConnectIntegration, useDisconnectIntegration, useIntegrations,
} from '@/store/queries/integrations';
import { PROVIDER_LABEL, type IntegrationProvider } from '@/types/integrations';

export interface SettingsToast { severity: 'success' | 'error'; message: string }

/** Connections state + the `?connected=` / `?integration_error=` result of the OAuth redirect. */
export function useSettings() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const integrations = useIntegrations();
  const connect = useConnectIntegration();
  const disconnect = useDisconnectIntegration();
  const [toast, setToast] = useState<SettingsToast | null>(null);

  useEffect(() => {
    const ok = params.get('connected');
    const err = params.get('integration_error');
    if (!ok && !err) return;
    setToast(ok
      ? { severity: 'success', message: `${PROVIDER_LABEL[ok as IntegrationProvider] ?? ok} connected.` }
      : { severity: 'error', message: err as string });
    integrations.refetch();
    router.replace(pathname);   // drop the query string so a refresh doesn't repeat the toast
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);

  const actionError = (connect.error || disconnect.error) as Error | null;

  return {
    integrations: integrations.data ?? [],
    loading: integrations.isLoading,
    error: ((integrations.error as Error | null) || actionError)?.message ?? null,
    busyProvider: (connect.isPending ? connect.variables : disconnect.isPending ? disconnect.variables : null) ?? null,
    connect: (p: IntegrationProvider) => connect.mutate(p),
    disconnect: (p: IntegrationProvider) => disconnect.mutate(p),
    toast,
    closeToast: () => setToast(null),
  };
}
