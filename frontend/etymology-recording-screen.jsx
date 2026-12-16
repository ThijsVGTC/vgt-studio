import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, Dialog,
    DialogActions, DialogContent, DialogTitle, LinearProgress,
    Link, Paper, Stack, TextField, Typography,
} from "@mui/material";
import { DirectUpload } from "./paired-workspace.jsx";
import { ExampleVideo } from "./example-pairs.jsx";
import { EtymologyPlayer } from "./etymology-pairs.jsx";
import { postSeriesAction } from "./etymology-series-actions.js";

export function EtymologyRecordingScreen({ dataUrl }) {
    const [data, setData] = useState(null);
    const [loadError, setLoadError] = useState("");
    const [retry, setRetry] = useState(0);
    const [phase, setPhase] = useState("idle");
    const [seconds, setSeconds] = useState(0);
    const [busy, setBusy] = useState(false);
    const [blocked, setBlocked] = useState(true);
    const [notice, setNotice] = useState(null);
    const [remarkOpen, setRemarkOpen] = useState(false);
    const [remark, setRemark] = useState("");

    const busyRef = useRef(false);
    const startedAt = useRef(0);

    useEffect(() => {
        const controller = new AbortController();
        setBlocked(true);
        setLoadError("");

        async function load() {
            try {
                const target = new URL(dataUrl, window.location.href);
                target.search = window.location.search;

                const response = await fetch(target.href, {
                    credentials: "same-origin",
                    cache: "no-store",
                    headers: { Accept: "application/json" },
                    signal: controller.signal,
                });

                if (
                    !response.headers.get("content-type")
                        ?.includes("application/json")
                ) {
                    throw new Error(
                        "Opnamescherm ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!response.ok || !result.recording) {
                    throw new Error(
                        result.error || "Opname ophalen mislukt."
                    );
                }

                if (!controller.signal.aborted) {
                    setData(result);
                    setPhase("idle");
                    setSeconds(0);
                    setBlocked(false);
                }
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setLoadError(failure.message);
                }
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

    useEffect(() => {
        if (phase !== "recording") return;

        const timer = window.setInterval(() => {
            setSeconds(
                Math.floor((Date.now() - startedAt.current) / 1000)
            );
        }, 250);

        return () => window.clearInterval(timer);
    }, [phase]);

    function startRecording() {
        if (busyRef.current || blocked) return;
        setNotice(null);
        setSeconds(0);
        startedAt.current = Date.now();
        setPhase("recording");
    }

    function stopRecording() {
        setSeconds(
            Math.floor((Date.now() - startedAt.current) / 1000)
        );
        setPhase("review");
    }

    function retryRecording() {
        setPhase("idle");
        setSeconds(0);
        setNotice(null);
    }

    async function act(url, values = {}) {
        if (!url || busyRef.current || blocked) return;

        busyRef.current = true;
        setBusy(true);
        setNotice(null);

        try {
            const target = await postSeriesAction(
                url,
                data.csrfToken,
                values
            );
            window.location.assign(target);
        } catch (failure) {
            setNotice({
                severity: "error",
                text: failure.message || "De actie is niet bevestigd.",
            });

            if (!failure.knownFailure) {
                setBlocked(true);
            }
        } finally {
            busyRef.current = false;
            setBusy(false);
        }
    }

    function approve() {
        act(data.series.approveUrl, {
            expected_revision: data.pair.revision,
            expected_updated_at: data.recording.updatedAt,
        });
    }

    function skip(event) {
        event.preventDefault();
        if (!remark.trim()) return;

        act(data.series.skipUrl, {
            remark: remark.trim(),
        });
    }

    async function copyFilename() {
        // verwijderd stukje + waarom: gebruik de door de server bepaalde naam.
        // const filename = (
        const filename = data.recording.filename || (
            `${data.recording.gloss}-ety-` +
            `${data.recording.pairNumber}.mp4`
        );

        try {
            if (!navigator.clipboard?.writeText) {
                throw new Error();
            }

            await navigator.clipboard.writeText(filename);

            setNotice({
                severity: "success",
                text: "Bestandsnaam gekopieerd.",
            });
        } catch {
            setNotice({
                severity: "info",
                text: "Selecteer de bestandsnaam en kopieer die handmatig.",
            });
        }
    }

    if (!data) {
        return loadError ? (
            <Alert
                severity="error"
                action={
                    <Button color="inherit"
                        onClick={() => setRetry((value) => value + 1)}>
                        Opnieuw
                    </Button>
                }
            >
                {loadError}
            </Alert>
        ) : (
            <Stack direction="row" spacing={2} alignItems="center"
                   role="status">
                <CircularProgress size={24} />
                <Typography>Opname laden…</Typography>
            </Stack>
        );
    }

    const item = data.recording;
    const reviewComments = (data.attempts || [])
        .filter((attempt) => attempt.remarks?.trim());
    const recordingRemark = item.remarks?.trim();
    const mirroredReview = data.examples && reviewComments.some(
        (attempt) => attempt.remarks.trim() === recordingRemark
    );
    const comments = [
        ...reviewComments.map((attempt) => ({
            source: "Videocontrole", text: attempt.remarks,
        })),
        ...(data.relatedComments || []),
    ];
    if (recordingRemark && !mirroredReview) {
        comments.unshift({ source: "Opnames", text: recordingRemark });
    }
    const series = data.series;
    const locked = busy || blocked;
    const canRecord = Boolean(
        series?.canApprove &&
        data.pair &&
        !data.pair.ambiguous
    );

    // verwijderd stukje + waarom: gebruik de door de server bepaalde naam.
    // const filename = (
    const filename = data.recording.filename || (
        `${item.gloss}-ety-${item.pairNumber}.mp4`
    );

    const duration = (
        `${Math.floor(seconds / 60).toString().padStart(2, "0")}:` +
        `${(seconds % 60).toString().padStart(2, "0")}`
    );

    return (
        <Stack spacing={2}>
            <Typography component="h1" variant="h4" fontWeight={700}>
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                Etymologie opnemen
                */}
                {data.examples ? "Voorbeeldzin" : "Etymologie"} opnemen
            </Typography>

            {series && (
                <Paper variant="outlined" sx={{ p: 2 }}>
                    <Stack spacing={2}>
                        <Typography component="h2" variant="h6">
                            {series.name}
                        </Typography>

                        <Typography variant="body2">
                            Opname {series.position} van {series.total}
                        </Typography>

                        <Stack direction="row" useFlexGap
                               flexWrap="wrap" spacing={2}>
                            {[
                                ["Totaal", series.total],
                                ["Goedgekeurd", series.approved],
                                ["Overgeslagen", series.skipped],
                                ["Nog te gaan", series.remaining],
                            ].map(([label, value]) => (
                                <Box key={label} sx={{ minWidth: 110 }}>
                                    <Typography variant="h5" fontWeight={700}>
                                        {value}
                                    </Typography>
                                    <Typography variant="body2">
                                        {label}
                                    </Typography>
                                </Box>
                            ))}
                        </Stack>

                        <LinearProgress
                            variant="determinate"
                            value={series.progressPercentage}
                            aria-label="Voltooiing opnamereeks"
                        />

                        <Typography variant="body2">
                            {series.progressPercentage}% voltooid
                        </Typography>
                    </Stack>
                </Paper>
            )}

            <Paper variant="outlined" sx={{ p: 2 }}>
                <Stack spacing={1.5}>
                    <Link href={item.detailUrl}
                          variant="h5" fontWeight={700}>
                        {item.gloss || "Zonder gloss"}
                    </Link>

                    <Typography variant="body2">
                        Signbank-ID: {item.signbankId}
                        {" · Paar: "}{item.pairNumber ?? "Nieuw"}
                    </Typography>

                    <Box>
                        <Chip label={item.statusLabel}
                              variant="outlined" size="small" />
                    </Box>

                    <Typography variant="body2">
                        Wie: {item.recordingBy || "Niet ingevuld"}
                        {" · Datum: "}{item.recordingDate || "Ongepland"}
                    </Typography>

                    <Stack component="section" spacing={1} aria-labelledby="recording-comments-heading">
                        <Typography id="recording-comments-heading" component="h2" variant="h6">
                            Opmerkingen
                        </Typography>
                        {comments.length === 0 && (
                            <Typography variant="body2">Geen opmerkingen.</Typography>
                        )}
                        {comments.map((comment, index) => (
                            <Box key={index}>
                                <Typography variant="body2" fontWeight={700}>
                                    {[comment.source, comment.type || comment.author].filter(Boolean).join(" · ")}
                                </Typography>
                                <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                                    {comment.text}
                                </Typography>
                            </Box>
                        ))}
                    </Stack>

                    <Typography component="h2" variant="h6">
                        Opnametekst
                    </Typography>

                    <Typography sx={{
                        whiteSpace: "pre-wrap",
                        overflowWrap: "anywhere",
                    }}>
                        {item.text || "Geen opnametekst ingevuld."}
                    </Typography>

                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    {item.pairNumber !== null && (
                    */}
                    {(item.filename || item.pairNumber !== null) && (
                        <Stack direction="row" useFlexGap
                               flexWrap="wrap" spacing={1}
                               alignItems="center">
                            <Typography component="code"
                                sx={{
                                    userSelect: "all",
                                    overflowWrap: "anywhere",
                                }}>
                                {filename}
                            </Typography>

                            <Button size="small" onClick={copyFilename}>
                                Bestandsnaam kopiëren
                            </Button>
                        </Stack>
                    )}
                </Stack>
            </Paper>

            {loadError && (
                <Alert severity="error">{loadError}</Alert>
            )}

            {notice && (
                <Alert severity={notice.severity}>{notice.text}</Alert>
            )}

            {data.examples && !series && data.canSubmit && <DirectUpload data={data} />}
            {!series && (
                <Alert severity="info">
                    Open deze opname via Start opnamereeks of Hervatten
                    om de opnamebediening te gebruiken.
                </Alert>
            )}

            {data.blockReason && !canRecord && (
                <Alert severity="info">{data.blockReason}</Alert>
            )}

            {series?.currentSkipped && (
                <Alert severity="info">
                    Deze opname is in deze reeks overgeslagen.
                </Alert>
            )}

            {canRecord && (
                <Paper variant="outlined" sx={{ p: 2 }}>
                    <Stack spacing={2}>
                        <Alert severity="info">
                            Handmatige bediening: bedien de externe camera
                            zelf. Deze knoppen sturen de camera nog niet aan.
                        </Alert>

                        {phase === "idle" && (
                            <Stack direction="row" spacing={1}
                                   useFlexGap flexWrap="wrap">
                                <Button variant="contained"
                                        disableElevation
                                        disabled={locked}
                                        onClick={startRecording}>
                                    Start opname
                                </Button>

                                <Button variant="outlined"
                                    disabled={locked}
                                    onClick={() => {
                                        setRemark("");
                                        setNotice(null);
                                        setRemarkOpen(true);
                                    }}>
                                    Overslaan met opmerking
                                </Button>

                                <Button
                                    href={series.previousUrl || undefined}
                                    disabled={locked || !series.previousUrl}>
                                    Vorige in reeks
                                </Button>

                                <Button
                                    disabled={locked}
                                    onClick={() => act(series.stopUrl)}>
                                    Opnamereeks beëindigen
                                </Button>
                            </Stack>
                        )}

                        {phase === "recording" && (
                            <Stack direction="row" spacing={2}
                                   alignItems="center">
                                <Typography role="status"
                                            variant="h5">
                                    {duration}
                                </Typography>

                                <Button variant="contained"
                                        color="error"
                                        onClick={stopRecording}>
                                    Stop opname
                                </Button>
                            </Stack>
                        )}

                        {phase === "review" && (
                            <Stack spacing={1}>
                                <Typography>
                                    Opname gestopt · {duration}
                                </Typography>

                                <Stack direction="row" spacing={1}
                                       useFlexGap flexWrap="wrap">
                                    <Button
                                        variant="contained"
                                        disableElevation
                                        disabled={locked}
                                        onClick={approve}>
                                        {busy
                                            ? "Opslaan…"
                                            : "Goedkeuren"}
                                    </Button>

                                    <Button
                                        variant="outlined"
                                        disabled={locked}
                                        onClick={retryRecording}>
                                        Opnieuw
                                    </Button>
                                </Stack>

                                <Typography variant="body2"
                                            color="text.secondary">
                                    Goedkeuren verwerkt de reeksregel.
                                    Het videobestand wordt later via
                                    bulk-upload toegevoegd.
                                </Typography>
                            </Stack>
                        )}
                    </Stack>
                </Paper>
            )}

            {series && !canRecord && (
                <Stack direction="row" spacing={1}
                       useFlexGap flexWrap="wrap">
                    <Button
                        href={series.previousUrl || undefined}
                        disabled={locked || !series.previousUrl}>
                        Vorige in reeks
                    </Button>

                    {series.nextPendingUrl && (
                        <Button variant="contained"
                                disableElevation
                                href={series.nextPendingUrl}
                                disabled={locked}>
                            Verder met reeks
                        </Button>
                    )}

                    <Button href={series.reportUrl} disabled={locked}>
                        Reeksoverzicht
                    </Button>

                    {series.canStop && (
                        <Button disabled={locked}
                            onClick={() => act(series.stopUrl)}>
                            Opnamereeks beëindigen
                        </Button>
                    )}
                </Stack>
            )}

            {phase === "idle" && (
                <Stack direction="row" spacing={1}
                       useFlexGap flexWrap="wrap">
                    <Button href={data.urls.list} disabled={busy}>
                        Terug naar opnamelijst
                    </Button>

                    <Button disabled={busy}
                        onClick={() => setRetry((value) => value + 1)}>
                        Status vernieuwen
                    </Button>
                </Stack>
            )}

            <Paper variant="outlined" sx={{ p: 2 }}>
                <Typography component="h2" variant="h6"
                            sx={{ mb: 2 }}>
                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    Huidige etymologievideo
                    */}
                    {data.examples ? "Huidige voorbeeldzinvideo" : "Huidige etymologievideo"}
                </Typography>

                <Stack spacing={2}>
                    {(data.pair?.videos ?? [])
                        .filter((video) => video.text.trim())
                        .map((video) => (
                            data.examples ? <ExampleVideo key={video.id} video={video} /> : <EtymologyPlayer
                                key={`${video.id}:${video.text}`}
                                url={video.text.trim()}
                                resolveUrl={data.urls.vimeoPreview}
                            />
                        ))}

                    {!(data.pair?.videos ?? [])
                        .some((video) => video.text.trim()) && (
                            <Typography>Geen video aanwezig.</Typography>
                        )}
                </Stack>
            </Paper>

            <Dialog
                open={remarkOpen}
                onClose={() => {
                    if (!busy) setRemarkOpen(false);
                }}
                disableEscapeKeyDown={busy}
                fullWidth
                maxWidth="sm"
            >
                <Box component="form" onSubmit={skip}>
                    <DialogTitle>Overslaan met opmerking</DialogTitle>

                    <DialogContent dividers>
                        <Stack spacing={2}>
                            {notice?.severity === "error" && (
                                <Alert severity="error">
                                    {notice.text}
                                </Alert>
                            )}

                            <TextField
                                label="Opmerking"
                                value={remark}
                                onChange={(event) =>
                                    setRemark(event.target.value)
                                }
                                multiline
                                minRows={4}
                                fullWidth
                                required
                                disabled={locked}
                                slotProps={{
                                    htmlInput: { maxLength: 5000 },
                                }}
                            />
                        </Stack>
                    </DialogContent>

                    <DialogActions>
                        <Button
                            disabled={busy}
                            onClick={() => setRemarkOpen(false)}>
                            Annuleren
                        </Button>

                        <Button type="submit"
                                variant="contained"
                                disableElevation
                                disabled={locked || !remark.trim()}>
                            Opslaan en volgende
                        </Button>
                    </DialogActions>
                </Box>
            </Dialog>
        </Stack>
    );
}