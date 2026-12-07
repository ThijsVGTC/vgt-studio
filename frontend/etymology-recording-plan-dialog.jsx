import React, { useRef, useState } from "react";
import {
    Alert, Box, Button, Dialog, DialogActions,
    DialogContent, DialogTitle, Stack, TextField,
    Typography,
} from "@mui/material";

export function EtymologyRecordingPlanDialog({
    row,
    csrfToken,
    onClose,
    onSaved,
}) {
    const [name, setName] = useState(row.recordingBy);
    const [date, setDate] = useState(row.recordingDate);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const savingRef = useRef(false);

    function close() {
        if (!savingRef.current) onClose();
    }

    async function save(event) {
        event.preventDefault();
        if (savingRef.current) return;

        const body = new URLSearchParams({
            recording_by: name.trim(),
            recording_date: date,
            expected_updated_at: row.updatedAt,
        });

        savingRef.current = true;
        setSaving(true);
        setError("");

        try {
            const response = await fetch(row.planUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body,
            });

            if (
                !response.headers.get("content-type")
                    ?.includes("application/json")
            ) {
                throw new Error(
                    "Geen opslagbevestiging ontvangen. " +
                    "Vernieuw de lijst om de planning te controleren."
                );
            }

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.error || "Planning opslaan mislukt."
                );
            }

            onSaved(result.message);
        } catch (failure) {
            setError(
                failure.message || "Planning opslaan mislukt."
            );
        } finally {
            savingRef.current = false;
            setSaving(false);
        }
    }

    return (
        <Dialog open onClose={close}
                disableEscapeKeyDown={saving}
                fullWidth maxWidth="sm">
            <Box component="form" onSubmit={save}>
                <DialogTitle>Planning wijzigen</DialogTitle>

                <DialogContent dividers>
                    <Stack spacing={2}>
                        <Typography fontWeight={700}>
                            {row.gloss} — paar {row.pairNumber ?? "Nieuw"}
                        </Typography>

                        {error && <Alert severity="error">{error}</Alert>}

                        <TextField
                            label="Wie doet de opname?"
                            value={name}
                            onChange={(event) => setName(event.target.value)}
                            disabled={saving}
                            fullWidth
                            slotProps={{
                                htmlInput: { maxLength: 255 },
                            }}
                        />

                        <TextField
                            type="date"
                            label="Opnamedatum"
                            value={date}
                            onChange={(event) => setDate(event.target.value)}
                            disabled={saving}
                            fullWidth
                            slotProps={{
                                inputLabel: { shrink: true },
                            }}
                        />

                        <Button
                            onClick={() => setDate("")}
                            disabled={saving || !date}
                            sx={{ alignSelf: "flex-start" }}
                        >
                            Datum wissen
                        </Button>

                        <Typography variant="body2" color="text.secondary">
                            {date
                                ? "Na opslaan staat deze opname bij Gepland."
                                : "Zonder datum staat deze opname bij Ongepland."}
                        </Typography>
                    </Stack>
                </DialogContent>

                <DialogActions>
                    <Button onClick={close} disabled={saving}>
                        Annuleren
                    </Button>
                    <Button type="submit" variant="contained"
                            disableElevation disabled={saving}>
                        {saving ? "Opslaan…" : "Opslaan"}
                    </Button>
                </DialogActions>
            </Box>
        </Dialog>
    );
}