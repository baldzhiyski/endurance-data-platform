import { useState } from 'react';
import { Alert, Button, Divider, Menu, MenuItem, Snackbar, Tooltip } from '@mui/material';
import { useDisconnectStrava, useStravaStatus, useSyncStrava } from '../../api/client';
import { useUrlState } from '../../app/useUrlState';

// Strava's brand orange and its chevron mark (path from the Simple Icons set).
const STRAVA_ORANGE = '#fc4c02';
const STRAVA_PATH =
  'M15.387 17.944l-2.089-4.116h-3.065L15.387 24l5.15-10.172h-3.066m-7.008-5.599l2.836 5.598h4.172L10.463 0l-7 13.828h4.169';

export function StravaMark({ size = 18, color = 'currentColor' }: { size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path d={STRAVA_PATH} fill={color} />
    </svg>
  );
}

/**
 * The Strava control in the top bar, in one of three states:
 *   not set up    greyed out, the tooltip says which file to fill in
 *   not connected the orange "Connect with Strava" button, a plain link, so the
 *                 browser goes to Strava's approval page and comes back
 *   connected     a badge; its menu offers "Sync now" (import what is new since
 *                 the last sync, the last 180 days the first time, then show
 *                 "My Strava") and "Disconnect"
 */
export function StravaConnect() {
  const status = useStravaStatus();
  const disconnect = useDisconnectStrava();
  const sync = useSyncStrava();
  const url = useUrlState();
  const [notice, setNotice] = useState<{ ok: boolean; text: string }>();
  const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null);

  if (status.isPending || status.error) return null;
  const { configured, connected } = status.data;

  if (!configured) {
    return (
      <Tooltip title="Add the Strava keys to backend/.env and set ENDURANCE_DATABASE_URL to enable this.">
        <span>
          <Button className="strava-button" disabled startIcon={<StravaMark />}>Connect with Strava</Button>
        </span>
      </Tooltip>
    );
  }

  if (!connected) {
    return (
      <Button className="strava-button" href="/api/strava/connect" startIcon={<StravaMark />}>
        Connect with Strava
      </Button>
    );
  }

  return (
    <>
      <Button
        className="strava-badge"
        onClick={(event) => setMenuAnchor(event.currentTarget)}
        startIcon={<StravaMark color={STRAVA_ORANGE} />}
        aria-haspopup="menu"
      >
        {sync.isPending ? 'Syncing…' : 'Strava connected'}
      </Button>
      <Menu anchorEl={menuAnchor} open={menuAnchor !== null} onClose={() => setMenuAnchor(null)}>
        <MenuItem
          disabled={sync.isPending}
          onClick={() => {
            setMenuAnchor(null);
            sync.mutate(undefined, {
              onSuccess: (result) => {
                const rejected = result.rejected ? `, ${result.rejected} with unusable data` : '';
                const text = result.landed
                  ? `Imported ${result.landed} new or changed activities${rejected}.`
                  : 'Everything is up to date.';
                setNotice({ ok: true, text });
                url.update({ source: 'strava', selected: undefined });
              },
              onError: (error) => setNotice({ ok: false, text: error.message }),
            });
          }}
        >
          {sync.isPending ? 'Syncing…' : 'Sync now'}
        </MenuItem>
        <Divider />
        <MenuItem
          disabled={disconnect.isPending}
          onClick={() =>
            disconnect.mutate(undefined, {
              onSuccess: () => url.update({ source: undefined, selected: undefined }),
              onSettled: () => setMenuAnchor(null),
            })
          }
        >
          Disconnect Strava
        </MenuItem>
      </Menu>
      <Snackbar open={notice !== undefined} autoHideDuration={6000} onClose={() => setNotice(undefined)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {notice ? <Alert severity={notice.ok ? 'success' : 'error'} variant="filled" onClose={() => setNotice(undefined)}>{notice.text}</Alert> : undefined}
      </Snackbar>
    </>
  );
}
