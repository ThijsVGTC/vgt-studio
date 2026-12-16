import React, { useState } from "react";
import {
  Alert, Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle,
} from "@mui/material";

export function RecordingRemoveButton({ row, csrfToken, disabled, onRemoved }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");

    try {
      const response = await fetch(row.removeUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { Accept: "application/json", "X-CSRFToken": csrfToken },
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || !result?.success) {
        setError(result?.error || "De opname kon niet uit de lijst worden verwijderd.");
        return;
      }

      setOpen(false);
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
        disabled={disabled}
        onClick={() => {
          setError("");
          setOpen(true);
        }}
      >
        Verwijderen
      </Button>
      <Dialog
        open={open}
        onClose={() => {
          if (!busy) setOpen(false);
        }}
        aria-label="Opname uit de lijst verwijderen"
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>Opname uit de lijst verwijderen?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            De opname voor <strong>{row.gloss}</strong> verdwijnt uit de opnamelijst.
            De video en de beoordelingsgeschiedenis blijven bewaard.
          </DialogContentText>
          {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button autoFocus onClick={() => setOpen(false)} disabled={busy}>Annuleren</Button>
          <Button color="error" variant="contained" onClick={remove} loading={busy}>
            Uit lijst verwijderen
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
