import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Button, Chip, CircularProgress, Link, Paper, Stack,
    Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography,
} from "@mui/material";
import { postSeriesAction } from "./etymology-series-actions.js";

export function EtymologySeriesReport({ dataUrl }) {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [retry, setRetry] = useState(0);
    const [busy, setBusy] = useState(false);
    const busyRef = useRef(false);

    useEffect(() => {
        const controller = new AbortController();
        setError("");
        async function load() {
            try {
                const response = await fetch(dataUrl, {
                    credentials: "same-origin", cache: "no-store",
                    headers: { Accept: "application/json" }, signal: controller.signal,
                });
                if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) throw new Error("Reeks ophalen mislukt.");
                const result = await response.json();
                if (!Array.isArray(result.items)) throw new Error("Onvolledige reeksgegevens ontvangen.");
                if (!controller.signal.aborted) setData(result);
            } catch (failure) {
                if (!controller.signal.aborted) setError(failure.message);
            }
        }
        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

    async function act(url, restart = false) {
        if (busyRef.current) return;
        if (restart && !window.confirm("De nog opneembare items opnieuw vanaf het begin behandelen? Reeds ingediende video's blijven behouden.")) return;
        busyRef.current = true;
        setBusy(true);
        setError("");
        try {
            window.location.assign(await postSeriesAction(url, data.csrfToken));
        } catch (failure) {
            setError(failure.message);
        } finally {
            busyRef.current = false;
            setBusy(false);
        }
    }

    if (!data) return error ? (
        <Alert severity="error" action={<Button color="inherit" onClick={() => setRetry((value) => value + 1)}>Opnieuw</Button>}>{error}</Alert>
    ) : <CircularProgress aria-label="Reeks laden" />;

    return (
        <Stack spacing={2}>
            <Typography component="h1" variant="h4" fontWeight={700}>{data.name}</Typography>
            {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
            <Typography>Etymologie · {data.statusLabel} · {data.processed} / {data.total} verwerkt · {data.skipped} overgeslagen</Typography>
            */}
            <Typography>{data.examples ? "Voorbeeldzin" : "Etymologie"} · {data.statusLabel} · {data.processed} / {data.total} verwerkt · {data.skipped} overgeslagen</Typography>
            {error && <Alert severity="error">{error}</Alert>}
            <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                {data.canEdit && data.status !== "VOLTOOID" && <Button variant="contained" disableElevation disabled={busy} onClick={() => act(data.urls.resume)}>Hervatten</Button>}
                {data.canEdit && <Button variant="outlined" disabled={busy} onClick={() => act(data.urls.restart, true)}>Herstarten</Button>}
                <Button href={data.urls.seriesList} disabled={busy}>Alle opnamereeksen</Button>
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                <Button href={data.urls.recordingList} disabled={busy}>Etymologieopnames</Button>
                */}
                <Button href={data.urls.recordingList} disabled={busy}>Terug naar opnames</Button>
            </Stack>
            <TableContainer component={Paper} variant="outlined">
                {/* verwijderd stukje + waarom: toegankelijke naam geldt voor beide typen.
                <Table aria-label="Etymologieopnamereeks">
                */}
                <Table aria-label="Opnamereeks">
                    <TableHead><TableRow><TableCell>Nr.</TableCell><TableCell>Gloss / paar</TableCell><TableCell>Reeksregel</TableCell><TableCell>Opnamestatus</TableCell></TableRow></TableHead>
                    <TableBody>
                        {data.items.map((item) => <TableRow key={item.id} hover>
                            <TableCell>{item.position}</TableCell>
                            <TableCell><Link href={item.screenUrl}>{item.gloss || "Zonder gloss"}</Link><Typography variant="caption" sx={{ display: "block" }}>Paar {item.pairNumber ?? "Nieuw"}</Typography></TableCell>
                            <TableCell><Chip size="small" variant="outlined" label={item.skipped ? "Overgeslagen" : item.processed ? "Verwerkt" : "Openstaand"} /></TableCell>
                            <TableCell>{item.statusLabel}</TableCell>
                        </TableRow>)}
                    </TableBody>
                </Table>
            </TableContainer>
        </Stack>
    );
}
