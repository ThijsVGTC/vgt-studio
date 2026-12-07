import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, Link, MenuItem,
    Paper, Stack, TextField, Typography,
} from "@mui/material";
import { EtymologyCamera } from "./etymology-camera.jsx";
import { EtymologyPlayer } from "./etymology-pairs.jsx";
import { EtymologySeriesNavigation } from "./etymology-series-navigation.jsx";

const dateFormat = new Intl.DateTimeFormat("nl-BE", {
    dateStyle: "short", timeStyle: "short", timeZone: "Europe/Brussels",
});

export function EtymologyRecordingScreen({ dataUrl }) {
    const [data, setData] = useState(null);
    const [loadError, setLoadError] = useState("");
    const [retry, setRetry] = useState(0);
    const [source, setSource] = useState("upload");
    const [file, setFile] = useState(null);
    const [preview, setPreview] = useState("");
    const [saving, setSaving] = useState(false);
    const [blocked, setBlocked] = useState(true);
    const [notice, setNotice] = useState(null);
    const savingRef = useRef(false);

    useEffect(() => {
        const controller = new AbortController();
        setBlocked(true);
        setLoadError("");

        async function load() {
            try {
                const target = new URL(dataUrl, window.location.href);
                target.search = window.location.search;
                const response = await fetch(target.href, {
                    credentials: "same-origin", cache: "no-store",
                    headers: { Accept: "application/json" },
                    signal: controller.signal,
                });
                if (!response.headers.get("content-type")?.includes("application/json")) {
                    throw new Error("Het opnamescherm kon niet laden. Controleer of je nog aangemeld bent.");
                }
                const result = await response.json();
                if (!response.ok || !result.recording) {
                    throw new Error(result.error || "Opname ophalen mislukt.");
                }
                if (!controller.signal.aborted) {
                    setData(result);
                    setBlocked(false);
                }
            } catch (failure) {
                if (!controller.signal.aborted) setLoadError(failure.message);
            }
        }
        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

    useEffect(() => {
        if (!file) {
            setPreview("");
            return;
        }
        const url = URL.createObjectURL(file);
        setPreview(url);
        return () => URL.revokeObjectURL(url);
    }, [file]);

    function chooseFile(selected) {
        if (!selected) return;
        if (!selected.size || selected.size > data.maxUploadBytes) {
            setNotice({ severity: "error", text: "Kies een niet-lege video van maximaal 250 MB." });
            return;
        }
        setFile(selected);
        setNotice(null);
    }

    async function submit(event) {
        event.preventDefault();
        if (!data?.canSubmit || blocked || savingRef.current || !file) return;

        const body = new FormData();
        body.set("source_type", source);
        body.set("video", file);
        body.set("expected_revision", data.pair.revision);
        body.set("expected_updated_at", data.recording.updatedAt);
        if (data.series) {
            body.set("series_id", String(data.series.id));
        }

        savingRef.current = true;
        setSaving(true);
        setNotice(null);

        try {
            const response = await fetch(data.urls.submit, {
                method: "POST", credentials: "same-origin",
                headers: { Accept: "application/json", "X-CSRFToken": data.csrfToken },
                body,
            });
            if (!response.headers.get("content-type")?.includes("application/json")) {
                throw new Error("Geen opslagbevestiging ontvangen. Klik op Opnamestatus controleren voordat je opnieuw indient.");
            }
            const result = await response.json();
            if (!response.ok || !result.success) {
                if (result.outcomeUnknown !== false) setBlocked(true);
                const errors = Object.values(result.errors || {})
                    .flat().map((error) => error.message).filter(Boolean);
                setNotice({
                    severity: "error",
                    text: errors.join(" ") || result.error || "Indienen mislukt.",
                });
                return;
            }

            setFile(null);
            setNotice({ severity: "success", text: result.message });
            setRetry((value) => value + 1);
        } catch (failure) {
            setBlocked(true);
            setNotice({
                severity: "error",
                text: failure.message || "Geen opslagbevestiging ontvangen. Controleer de opnamestatus.",
            });
        } finally {
            savingRef.current = false;
            setSaving(false);
        }
    }

    if (!data) {
        return loadError ? (
            <Alert severity="error" action={<Button color="inherit" onClick={() => setRetry((value) => value + 1)}>Opnieuw</Button>}>
                {loadError}
            </Alert>
        ) : (
            <Stack direction="row" spacing={2} alignItems="center" role="status">
                <CircularProgress size={24} /><Typography>Opname laden…</Typography>
            </Stack>
        );
    }

    const item = data.recording;
    const disabled = saving || blocked || !data.canSubmit;

    return (
        <Stack spacing={2}>
            <Stack direction="row" useFlexGap flexWrap="wrap" spacing={1} alignItems="center" justifyContent="space-between">
                <Typography component="h1" variant="h4" fontWeight={700}>Etymologie opnemen</Typography>
                <Button href={data.urls.list} disabled={saving}>Terug naar opnamelijst</Button>
            </Stack>
            <EtymologySeriesNavigation
                series={data.series}
                csrfToken={data.csrfToken}
                disabled={saving || blocked}
                hasUnsavedVideo={Boolean(file)}
            />
            <Paper variant="outlined" sx={{ p: 2 }}>
                <Stack spacing={1}>
                    <Link href={item.detailUrl} variant="h6" fontWeight={700}>{item.gloss || "Zonder gloss"}</Link>
                    <Typography variant="body2">Signbank-ID: {item.signbankId} · Paar: {item.pairNumber ?? "Nieuw"}</Typography>
                    <Box><Chip label={item.statusLabel} variant="outlined" size="small" /></Box>
                    <Typography variant="body2">Wie: {item.recordingBy || "Nog niet ingevuld"} · Datum: {item.recordingDate || "Ongepland"}</Typography>
                    <Typography component="h2" variant="subtitle1" fontWeight={700}>Opnametekst</Typography>
                    <Typography sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{item.text || "Geen opnametekst ingevuld."}</Typography>
                    {item.remarks && <Typography sx={{ whiteSpace: "pre-wrap" }}>{item.remarks}</Typography>}
                </Stack>
            </Paper>

            {loadError && <Alert severity="error">{loadError}</Alert>}
            {notice && <Alert severity={notice.severity}>{notice.text}</Alert>}
            {data.blockReason && <Alert severity="info">{data.blockReason}</Alert>}

            <Button onClick={() => setRetry((value) => value + 1)} disabled={saving} sx={{ alignSelf: "flex-start" }}>Opnamestatus controleren</Button>

            {data.canSubmit && (
                <Paper component="form" variant="outlined" onSubmit={submit} sx={{ p: 2 }}>
                    <Stack spacing={2}>
                        <Typography component="h2" variant="h6">Nieuwe video</Typography>
                        <TextField select label="Videobron" value={source} disabled={disabled}
                            onChange={(event) => { setSource(event.target.value); setFile(null); }}>
                            <MenuItem value="upload">Video uploaden</MenuItem>
                            <MenuItem value="webcam">Cameraopname</MenuItem>
                        </TextField>

                        {source === "upload" && (
                            <Button component="label" variant="outlined" disabled={disabled}>
                                Videobestand kiezen
                                <input type="file" accept="video/*" hidden disabled={disabled}
                                    onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = ""; }} />
                            </Button>
                        )}

                        {source === "webcam" && !file && !disabled && (
                            <EtymologyCamera onRecorded={chooseFile} onCancel={() => setSource("upload")} />
                        )}

                        {file && <Typography variant="body2">{file.name}</Typography>}
                        {preview && <Box component="video" src={preview} controls playsInline sx={{ width: "100%", maxHeight: 420, bgcolor: "#000" }} />}
                        {file && <Button disabled={disabled} onClick={() => setFile(null)}>Andere video / opnieuw opnemen</Button>}

                        <Typography variant="body2" color="text.secondary">De video gaat eerst naar videocontrole. De bestaande Signbank-video blijft tot goedkeuring behouden.</Typography>
                        <Button type="submit" variant="contained" disableElevation disabled={disabled || !file}>
                            {saving ? "Video verwerken en indienen…" : "Indienen voor videocontrole"}
                        </Button>
                    </Stack>
                </Paper>
            )}

            <Paper variant="outlined" sx={{ p: 2 }}>
                <Typography component="h2" variant="h6" sx={{ mb: 2 }}>Huidige video in Signbank</Typography>
                <Stack spacing={2}>
                    {(data.pair?.videos ?? []).filter((video) => video.text.trim()).map((video) => (
                        <EtymologyPlayer key={`${video.id}:${video.text}`} url={video.text.trim()} resolveUrl={data.urls.vimeoPreview} />
                    ))}
                    {!(data.pair?.videos ?? []).some((video) => video.text.trim()) && <Typography>Geen video aanwezig.</Typography>}
                </Stack>
            </Paper>

            <Typography component="h2" variant="h6">Ingediende videopogingen</Typography>
            {!data.attempts.length && <Typography>Nog geen video ingediend.</Typography>}
            {data.attempts.map((attempt) => (
                <Paper key={attempt.id} variant="outlined" sx={{ p: 2 }}>
                    <Stack spacing={1}>
                        <Box><Chip label={attempt.statusLabel} variant="outlined" /></Box>
                        <Typography variant="caption">Ingediend: {dateFormat.format(new Date(attempt.uploadedAt))}</Typography>
                        {attempt.videoUrl && <Box component="video" src={attempt.videoUrl} controls playsInline preload="metadata" sx={{ width: "100%", maxHeight: 360, bgcolor: "#000" }} />}
                        {attempt.remarks && <Alert severity={attempt.status === "REJECTED" ? "warning" : "info"}>{attempt.remarks}</Alert>}
                    </Stack>
                </Paper>
            ))}
        </Stack>
    );
}
