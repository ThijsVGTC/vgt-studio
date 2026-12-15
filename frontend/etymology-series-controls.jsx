import React, { useRef, useState } from "react";
import {
    Alert, Button, MenuItem, Paper, Stack, TextField, Typography,
} from "@mui/material";
import { postSeriesAction } from "./etymology-series-actions.js";

export function EtymologySeriesControls({ data, selectedIds = [], loading = false, onClearSelection }) {
    const [name, setName] = useState("");
    const [scope, setScope] = useState("filtered");
    const [busy, setBusy] = useState(false);
    const [blocked, setBlocked] = useState(false);
    const [error, setError] = useState("");
    const busyRef = useRef(false);

    const eligibleTab = ["UNPLANNED", "PLANNED"].includes(data.tab);
    const filteredIds = (data.matchingItems ?? []).map((item) => item.id);
    const ids = scope === "selected" ? selectedIds : filteredIds;

    async function start(event) {
        event.preventDefault();
        if (busyRef.current || blocked || loading || !eligibleTab || !ids.length || ids.length > 500) return;
        busyRef.current = true;
        setBusy(true);
        setError("");
        try {
            const target = await postSeriesAction(data.urls.startSeries, data.csrfToken, {
                name: name.trim(),
                recording_ids: JSON.stringify(ids),
            });
            window.location.assign(target);
        } catch (failure) {
            setError(failure.message);
            if (!failure.knownFailure) setBlocked(true);
        } finally {
            busyRef.current = false;
            setBusy(false);
        }
    }

    return (
        <Paper component="form" variant="outlined" onSubmit={start} sx={{ p: 2 }}>
            <Stack spacing={1.5}>
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                <Typography component="h2" variant="h6" fontWeight={700}>Opnamereeks Etymologie</Typography>
                */}
                <Typography component="h2" variant="h6" fontWeight={700}>Opnamereeks {data.examples ? "Voorbeeldzin" : "Etymologie"}</Typography>
                {error && <Alert severity="error">{error}</Alert>}
                {!eligibleTab && <Typography variant="body2">Start een reeks vanuit Ongepland of Gepland.</Typography>}
                <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center">
                    <TextField size="small" label="Naam opnamereeks" value={name}
                        onChange={(event) => setName(event.target.value)} disabled={busy || blocked}
                        slotProps={{ htmlInput: { maxLength: 255 } }} />
                    <TextField select size="small" label="Opnames voor de reeks" value={scope}
                        onChange={(event) => setScope(event.target.value)} disabled={busy || blocked}
                        sx={{ minWidth: 240 }}>
                        <MenuItem value="filtered">Gefilterde lijst ({filteredIds.length})</MenuItem>
                        <MenuItem value="selected">Alleen selectie ({selectedIds.length})</MenuItem>
                    </TextField>
                    <Button type="submit" variant="contained" disableElevation
                        disabled={busy || blocked || loading || !eligibleTab || !ids.length || ids.length > 500}>
                        {busy ? "Reeks starten…" : `Start opnamereeks (${ids.length})`}
                    </Button>
                    <Button href={data.urls.seriesList} disabled={busy}>Bestaande opnamereeksen</Button>
                    <Button disabled={busy || !selectedIds.length} onClick={onClearSelection}>Selectie wissen</Button>
                </Stack>
                {ids.length > 500 && <Alert severity="info">Een reeks bevat maximaal 500 opnames. Verfijn de zoekopdracht of kies Alleen selectie.</Alert>}
            </Stack>
        </Paper>
    );
}
