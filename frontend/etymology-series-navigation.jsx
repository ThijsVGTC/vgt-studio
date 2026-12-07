import React, { useRef, useState } from "react";
import { Alert, Button, LinearProgress, Paper, Stack, Typography } from "@mui/material";
import { postSeriesAction } from "./etymology-series-actions.js";

export function EtymologySeriesNavigation({ series, csrfToken, disabled = false, hasUnsavedVideo = false }) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const busyRef = useRef(false);
    if (!series) return null;

    function mayLeave(event) {
        if (hasUnsavedVideo && !window.confirm("Deze video is nog niet ingediend. Wil je dit opnamescherm verlaten?")) {
            event?.preventDefault();
            return false;
        }
        return true;
    }

    async function act(url) {
        if (disabled || busyRef.current || !mayLeave()) return;
        busyRef.current = true;
        setBusy(true);
        setError("");
        try {
            const target = await postSeriesAction(url, csrfToken);
            window.location.assign(target);
        } catch (failure) {
            setError(failure.message);
        } finally {
            busyRef.current = false;
            setBusy(false);
        }
    }

    const locked = disabled || busy;
    return (
        <Paper variant="outlined" sx={{ p: 2 }}>
            <Stack spacing={1.5}>
                <Typography component="h2" variant="h6" fontWeight={700}>{series.name}</Typography>
                <Typography variant="body2">Opname {series.position} van {series.total} · {series.processed} verwerkt · {series.skipped} overgeslagen · {series.statusLabel}</Typography>
                <LinearProgress variant="determinate" value={series.total ? series.processed / series.total * 100 : 0} aria-label="Voortgang opnamereeks" />
                {error && <Alert severity="error">{error}</Alert>}
                {series.currentSkipped && <Alert severity="info">Deze opname is in deze reeks overgeslagen.</Alert>}
                {series.currentProcessed && !series.currentSkipped && <Alert severity="success">Deze reeksregel is verwerkt. De video wordt afzonderlijk gecontroleerd.</Alert>}
                <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                    <Button href={series.previousUrl || undefined} disabled={locked || !series.previousUrl} onClick={mayLeave}>Vorige</Button>
                    <Button href={series.nextUrl || undefined} disabled={locked || !series.nextUrl} onClick={mayLeave}>Volgende</Button>
                    {series.currentProcessed && series.nextPendingUrl && <Button variant="contained" disableElevation href={series.nextPendingUrl} disabled={locked} onClick={mayLeave}>Volgende openstaande opname</Button>}
                    {series.canSkip && <Button variant="outlined" disabled={locked} onClick={() => act(series.skipUrl)}>Overslaan</Button>}
                    {series.canStop && <Button variant="outlined" disabled={locked} onClick={() => act(series.stopUrl)}>Reeks onderbreken</Button>}
                    <Button href={series.reportUrl} disabled={locked} onClick={mayLeave}>Reeksoverzicht</Button>
                </Stack>
            </Stack>
        </Paper>
    );
}
