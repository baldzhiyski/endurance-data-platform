import { Alert, Snackbar } from '@mui/material';
import { useUrlState } from '../../app/useUrlState';

// What the backend's callback reports in ?strava=..., in words for the athlete.
const MESSAGES: Record<string, { severity: 'success' | 'info' | 'error'; text: string }> = {
  connected: { severity: 'success', text: 'Strava is connected.' },
  denied: { severity: 'info', text: 'Strava was not connected: access was declined.' },
  'missing-scope': { severity: 'error', text: 'Strava was connected without activity access. Connect again and keep "View data about your activities" ticked.' },
  failed: { severity: 'error', text: 'Strava did not accept the sign-in. Please try again.' },
};

/** A short message after returning from Strava. Closing it removes ?strava= from the URL. */
export function StravaOutcome() {
  const url = useUrlState();
  const outcome = url.get('strava');
  const message = outcome ? MESSAGES[outcome] : undefined;
  const close = () => url.update({ strava: undefined }, false);

  return (
    <Snackbar open={message !== undefined} autoHideDuration={6000} onClose={close} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
      {message ? <Alert severity={message.severity} onClose={close} variant="filled">{message.text}</Alert> : undefined}
    </Snackbar>
  );
}
