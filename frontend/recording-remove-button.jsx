import React, { useState } from "react";
import {
  Alert, Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle,
} from "@mui/material";

export function RecordingRemoveButton({
  row, removeUrl, recordingIds, csrfToken, disabled, onRemoved,
}) {
  const [confirmation, setConfirmation] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isSelection = recordingIds !== undefined;
  const count = confirmation?.ids?.length ?? recordingIds?.length;
  const title = isSelection
    ? `${count} ${count === 1 ? "opname" : "opnames"} uit de lijst verwijderen?`
    : "Opname uit de lijst verwijderen?";

  async function remove() {
    setBusy(true);
    setError("");

    try {
      const body = isSelection
        ? new URLSearchParams({ recording_ids: JSON.stringify(confirmation.ids) })
        : undefined;
      const response = await fetch(removeUrl ?? row.removeUrl, {
        body,
        method: "POST",
        credentials: "same-origin",
        headers: { Accept: "application/json", "X-CSRFToken": csrfToken },
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || !result?.success) {
        setError(result?.error || "De opname kon niet uit de lijst worden verwijderd.");
        return;
      }

      setConfirmation(null);
      onRemoved();
    } catch {
      setError("De wijziging kon niet worden bevestigd. Probeer opnieuw.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button
        color="error"
        size="small"
        disabled={disabled || (isSelection && recordingIds.length === 0)}
        aria-label={isSelection ? undefined : `Verwijder opname voor ${row.gloss} uit de lijst`}
        onClick={() => {
          setError("");
          setConfirmation({ ids: recordingIds });
        }}
      >
        {isSelection ? `Selectie verwijderen (${recordingIds.length})` : "Verwijderen"}
      </Button>
      <Dialog
        open={Boolean(confirmation)}
        onClose={() => {
          if (!busy) setConfirmation(null);
        }}
        aria-label={title}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>{title}</DialogTitle>
        <DialogContent>
          <DialogContentText>
            {isSelection ? (
              "Alleen de aangevinkte opnames verdwijnen uit de lijst."
            ) : (
              <>De opname voor <strong>{row.gloss}</strong> verdwijnt uit de opnamelijst.</>
            )}{" "}
            Video’s en beoordelingsgeschiedenis blijven bewaard.
          </DialogContentText>
          {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button autoFocus onClick={() => setConfirmation(null)} disabled={busy}>Annuleren</Button>
          <Button color="error" variant="contained" onClick={remove} loading={busy}>
            Uit lijst verwijderen
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
