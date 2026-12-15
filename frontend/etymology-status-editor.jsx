import React, { useRef, useState } from "react";
import {
    Alert, Button, MenuItem, Paper, Stack,
    TextField, Typography,
} from "@mui/material";

const options = [
    ["ADDED", "Pas toegevoegd"],
    ["DISCUSS", "Te bespreken"],
    ["APPROVED", "Goedgekeurd"],
];

export function EtymologyStatusEditor({
    row,
    csrfToken,
    disabled = false,
    onBusyChange,
    onChanged,
}) {
    const [currentStatus, setCurrentStatus] = useState(row.status);
    const [currentLabel, setCurrentLabel] = useState(row.status_label);
    const [selected, setSelected] = useState(
        options.some(([value]) => value === row.status)
            ? row.status
            : ""
    );
    const [saving, setSaving] = useState(false);
    const [notice, setNotice] = useState(null);
    const savingRef = useRef(false);

    async function save(event) {
        event.preventDefault();

        if (
            disabled ||
            savingRef.current ||
            !selected ||
            selected === currentStatus
        ) {
            return;
        }

        savingRef.current = true;
        setSaving(true);
        setNotice(null);
        onBusyChange?.(true);

        try {
            const body = new URLSearchParams({
                status: selected,
                editorial_revision: row.editorial_revision || "",
                expected_status: currentStatus,
            });

            const response = await fetch(row.status_url, {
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
                    "Heropen het venster om de status te controleren."
                );
            }

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.error || "Status opslaan mislukt."
                );
            }

            setCurrentStatus(result.status);
            setCurrentLabel(result.statusLabel);
            setSelected(result.status);
            setNotice({
                severity: "success",
                text: "Status opgeslagen.",
            });
            onChanged?.();
        } catch (failure) {
            setNotice({
                severity: "error",
                text: failure.message || "Status opslaan mislukt.",
            });
        } finally {
            savingRef.current = false;
            setSaving(false);
            onBusyChange?.(false);
        }
    }

    return (
        <Paper
            component="form"
            variant="outlined"
            onSubmit={save}
            sx={{ p: 2, mb: 2 }}
        >
            <Stack spacing={1.5}>
                <Typography component="h3" variant="subtitle1"
                            fontWeight={700}>
                    Status
                </Typography>

                <Typography variant="body2">
                    Huidige status: {currentLabel}
                </Typography>

                {notice && (
                    <Alert severity={notice.severity}>
                        {notice.text}
                    </Alert>
                )}

                {/* verwijderd stukje + waarom: toon geen inactief formulier bij een vaste opnamestatus.
                <Stack direction="row" useFlexGap flexWrap="wrap"
                       spacing={1} alignItems="center">
                */}
                {row.status_url ? <Stack direction="row" useFlexGap spacing={1}
                       sx={{ flexWrap: "wrap", alignItems: "center" }}>
                    <TextField
                        select
                        size="small"
                        label="Nieuwe status"
                        value={selected}
                        disabled={disabled || saving || !row.status_url}
                        onChange={(event) =>
                            setSelected(event.target.value)
                        }
                        sx={{ minWidth: 220 }}
                    >
                        <MenuItem value="" disabled>
                            Kies een status
                        </MenuItem>

                        {options.map(([value, label]) => (
                            <MenuItem key={value} value={value}>
                                {label}
                            </MenuItem>
                        ))}
                    </TextField>

                    <Button
                        type="submit"
                        variant="contained"
                        disableElevation
                        disabled={
                            disabled ||
                            saving ||
                            !row.status_url ||
                            !selected ||
                            selected === currentStatus
                        }
                        sx={{ textTransform: "none" }}
                    >
                        {saving ? "Opslaan…" : "Status opslaan"}
                    </Button>
                </Stack> : <Typography variant="body2">
                    {row.status === "QUEUED" ? "De opname bepaalt de werkstatus." : "Status niet wijzigbaar."}
                </Typography>}
            </Stack>
        </Paper>
    );
}