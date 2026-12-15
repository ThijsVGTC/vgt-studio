import React, { useEffect, useRef, useState } from "react";
import { EtymologyVideoReviewActions } from "./etymology-video-review-actions.jsx";
import {
    Alert, Box, Button, Chip, CircularProgress, Dialog,
    DialogActions, DialogContent, DialogTitle, Link,
    Pagination, Paper, Stack, Tab, Table, TableBody,
    TableCell, TableContainer, TableHead, TableRow,
    Tabs, TextField, Typography,
} from "@mui/material";
import { ExampleVideo } from "./example-pairs.jsx";
import { EtymologyPlayer } from "./etymology-pairs.jsx";

const dateFormat = new Intl.DateTimeFormat("nl-BE", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "Europe/Brussels",
});

function statusColor(status) {
    return {
        PENDING: "info",
        PROCESSING: "info",
        APPROVED: "success",
        REJECTED: "error",
        CHECK_REQUIRED: "warning",
    }[status] || "default";
}

export function EtymologyVideoReview({ dataUrl, listUrl }) {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [retry, setRetry] = useState(0);
    const [reviewRow, setReviewRow] = useState(null);
    const [reviewBusy, setReviewBusy] = useState(false);
    const [notice, setNotice] = useState("");
    const [warning, setWarning] = useState("");
    const [queueStale, setQueueStale] = useState(false);
    const reviewBusyRef = useRef(false);

    function changeReviewBusy(value) {
        reviewBusyRef.current = value;
        setReviewBusy(value);
    }

    function closeReview() {
        if (!reviewBusyRef.current) {
            setReviewRow(null);
        }
    }

    function openReview(row) {
        if (reviewBusyRef.current || loading || queueStale) return;

        setNotice("");
        setWarning("");
        setReviewRow(row);
    }

    function refreshList() {
        if (reviewBusyRef.current) return;

        setReviewRow(null);
        setLoading(true);
        setQueueStale(true);
        setRetry((value) => value + 1);
    }

    async function handleReviewed(result) {
        setNotice(result.message || "Beoordeling opgeslagen.");
        setWarning(result.warning || "");
        setReviewRow(null);
        setLoading(true);
        setQueueStale(true);
        setError("");

        try {
            const target = new URL(dataUrl, window.location.href);
            target.search = window.location.search;
            target.searchParams.set("status", "PENDING");
            target.searchParams.set("page", "1");

            if (data.query) {
                target.searchParams.set("q", data.query);
            } else {
                target.searchParams.delete("q");
            }

            const response = await fetch(target.href, {
                credentials: "same-origin",
                cache: "no-store",
                headers: { Accept: "application/json" },
            });

            if (
                !response.ok ||
                response.redirected ||
                !response.headers.get("content-type")
                    ?.includes("application/json")
            ) {
                throw new Error("Volgende video ophalen mislukt.");
            }

            const next = await response.json();

            if (
                !Array.isArray(next.rows) ||
                next.status !== "PENDING" ||
                next.rows.some((row) => row.status !== "PENDING")
            ) {
                throw new Error("Onvolledige wachtlijst ontvangen.");
            }

            const pageUrl = new URL(listUrl, window.location.href);
            pageUrl.search = target.search;

            window.history.replaceState(
                window.history.state,
                "",
                pageUrl.href
            );

            setData(next);
            setQueueStale(false);
            setReviewRow(next.rows[0] || null);

            if (next.rows.length === 0) {
                setNotice(
                    (result.message || "Beoordeling opgeslagen.") +
                    " Geen wachtende video's meer binnen deze zoekopdracht."
                );
            }
        } catch {
            setError(
                "De beoordeling is opgeslagen, maar de volgende video " +
                "kon niet worden opgehaald. Klik op Vernieuwen."
            );
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        const controller = new AbortController();
        const target = new URL(dataUrl, window.location.href);
        target.search = window.location.search;

        setLoading(true);
        setError("");

        async function load() {
            try {
                const response = await fetch(target.href, {
                    credentials: "same-origin",
                    cache: "no-store",
                    headers: { Accept: "application/json" },
                    signal: controller.signal,
                });

                if (
                    !response.ok ||
                    !response.headers.get("content-type")
                        ?.includes("application/json")
                ) {
                    throw new Error(
                        "Videocontrole ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!Array.isArray(result.rows)) {
                    throw new Error(
                        "Onvolledige controlegegevens ontvangen."
                    );
                }

                if (!controller.signal.aborted) {
                    setData(result);
                    setQueueStale(false);
                }
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setError(
                        failure.message || "Ophalen mislukt."
                    );
                }
            } finally {
                if (!controller.signal.aborted) {
                    setLoading(false);
                }
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

            if (reviewBusyRef.current) return;
    function changeParam(key, value) {
        const target = new URL(listUrl, window.location.href);
        target.search = window.location.search;
        target.searchParams.set(key, String(value));

        if (key !== "page") {
            target.searchParams.delete("page");
        }

        window.location.assign(target.href);
    }

    function search(event) {
        event.preventDefault();
            if (reviewBusyRef.current) return;

        const fields = new FormData(event.currentTarget);
        const query = String(fields.get("q") || "").trim();
        const target = new URL(listUrl, window.location.href);

        target.searchParams.set("status", data.status);

        if (query) {
            target.searchParams.set("q", query);
        }

        window.location.assign(target.href);
    }

    if (!data) {
        return error ? (
            <Alert
                severity="error"
                action={
                    <Button color="inherit"
                        onClick={() => setRetry((value) => value + 1)}>
                        Opnieuw
                    </Button>
                }
            >
                {error}
            </Alert>
        ) : (
            <Stack direction="row" spacing={2}
                   alignItems="center" role="status">
                <CircularProgress size={24} />
                <Typography>Videocontrole laden…</Typography>
            </Stack>
        );
    }

    return (
        <Stack spacing={2}>
            <Stack direction="row" spacing={1}
                   useFlexGap flexWrap="wrap"
                   alignItems="center"
                   justifyContent="space-between">
                <Typography component="h1" variant="h4"
                            fontWeight={700}>
                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    Videocontrole Etymologie
                    */}
                    Videocontrole {data.examples ? "Voorbeeldzin" : "Etymologie"}
                </Typography>

                <Stack direction="row" spacing={1}
                       alignItems="center">
                    <Typography variant="body2">
                        {data.filteredCount} video’s
                    </Typography>

                    <Button
                        disabled={loading || reviewBusy}
                        onClick={refreshList}
                    >
                        Vernieuwen
                    </Button>

                    <Button href={data.urls.recordings}>
                        {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                        Etymologieopnames
                        */}
                        {data.examples ? "Voorbeeldzinopnames" : "Etymologieopnames"}
                    </Button>
                </Stack>
            </Stack>

            {data.canReview && !data.hasSignbankIdentity && (
                <Alert severity="warning">
                    Je account is niet gekoppeld aan een actieve
                    Signbank-gebruiker. Video’s goedkeuren is daarom
                    niet beschikbaar.
                </Alert>
            )}

            <Paper variant="outlined">
                <Tabs
                    value={data.status}
                    onChange={(_, value) =>
                        changeParam("status", value)
                    }
                    variant="scrollable"
                    scrollButtons="auto"
                    aria-label="Status videocontrole">
                    {data.tabs.map((tab) => (
                        <Tab
                            key={tab.value}
                            value={tab.value}
                            label={`${tab.label} (${tab.count})`}
                            sx={{ textTransform: "none" }}
                        />
                    ))}
                </Tabs>
            </Paper>

            <Paper component="form" variant="outlined"
                   onSubmit={search} sx={{ p: 1.5 }}>
                <Stack direction="row" spacing={1}
                       useFlexGap flexWrap="wrap"
                       alignItems="center">
                    <TextField
                        size="small"
                        type="search"
                        name="q"
                        label="Zoeken"
                        placeholder="Gloss, ID of tekst…"
                        defaultValue={data.query}
                    />

                    <Button type="submit"
                            variant="contained"
                            disableElevation>
                        Zoeken
                    </Button>

                    <Button href={listUrl}>Wissen</Button>
                </Stack>
            </Paper>

            {error && (
                <Alert severity="error">{error}</Alert>
            )}

            {notice && (
                <Alert severity="success">{notice}</Alert>
            )}

            {warning && (
                <Alert severity="warning">{warning}</Alert>
            )}

            <TableContainer component={Paper} variant="outlined">
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                <Table aria-label="Videocontrole etymologie"
                */}
                <Table aria-label="Videocontrole"
                       sx={{ minWidth: 950 }}>
                    <TableHead>
                        <TableRow>
                            <TableCell>Gloss / paar</TableCell>
                            <TableCell>Status</TableCell>
                            <TableCell>Ingediend door</TableCell>
                            <TableCell>Ingediend op</TableCell>
                            <TableCell>Controleopmerking</TableCell>
                            <TableCell>Actie</TableCell>
                        </TableRow>
                    </TableHead>

                    <TableBody>
                        {data.rows.map((row) => (
                            <TableRow key={row.id} hover
                                sx={{
                                    "& > td": {
                                        verticalAlign: "top",
                                    },
                                }}>
                                <TableCell>
                                    <Stack spacing={0.75}>
                                        <Link href={row.detailUrl}
                                              fontWeight={700}>
                                            {row.gloss || "Zonder gloss"}
                                        </Link>

                                        <Typography variant="caption">
                                            Signbank-ID: {row.signbankId}
                                        </Typography>

                                        <Typography variant="caption">
                                            Paar: {row.pairNumber}
                                        </Typography>

                                        {row.sourceConflict && (
                                            <Chip
                                                size="small"
                                                color="warning"
                                                variant="outlined"
                                                label="Controleer koppeling"
                                            />
                                        )}
                                    </Stack>
                                </TableCell>

                                <TableCell>
                                    <Chip
                                        size="small"
                                        variant="outlined"
                                        label={row.statusLabel}
                                        color={statusColor(row.status)}
                                    />
                                </TableCell>

                                <TableCell>
                                    {row.uploadedBy || "—"}
                                </TableCell>

                                <TableCell sx={{
                                    whiteSpace: "nowrap",
                                }}>
                                    {dateFormat.format(
                                        new Date(row.uploadedAt)
                                    )}
                                </TableCell>

                                <TableCell sx={{
                                    maxWidth: 350,
                                    whiteSpace: "pre-wrap",
                                    overflowWrap: "anywhere",
                                }}>
                                    {row.reviewRemarks || "—"}
                                </TableCell>

                                <TableCell>
                                    <Button
                                        variant="outlined"
                                        size="small"
                                        disabled={
                                            loading ||
                                            reviewBusy ||
                                            queueStale
                                        }
                                        onClick={() => openReview(row)}
                                    >
                                        Bekijken
                                    </Button>
                                </TableCell>
                            </TableRow>
                        ))}

                        {data.rows.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={6}>
                                    Geen video’s gevonden.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </TableContainer>

            <Box sx={{
                display: "flex",
                justifyContent: "center",
            }}>
                <Pagination
                    count={data.pageCount}
                    page={data.page}
                    disabled={loading}
                    onChange={(_, page) =>
                        changeParam("page", page)
                    }
                    color="primary"
                />
            </Box>

            <Dialog
                open={Boolean(reviewRow)}
                onClose={closeReview}
                disableEscapeKeyDown={reviewBusy}
                fullWidth
                maxWidth="lg"
            >
                <DialogTitle>
                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    {reviewRow?.gloss || "Etymologie"}
                    */}
                    {reviewRow?.gloss || (data.examples ? "Voorbeeldzin" : "Etymologie")}
                    {" — paar "}{reviewRow?.pairNumber}
                </DialogTitle>

                <DialogContent key={reviewRow?.id} dividers>
                    {reviewRow && (
                        <Stack spacing={2}>
                            <Box>
                                <Chip
                                    label={reviewRow.statusLabel}
                                    color={statusColor(reviewRow.status)}
                                    variant="outlined"
                                />
                            </Box>

                            {reviewRow.sourceConflict && (
                                <Alert severity="warning">
                                    {reviewRow.sourceConflict}
                                </Alert>
                            )}

                            <Box sx={{
                                display: "grid",
                                gridTemplateColumns: {
                                    xs: "1fr",
                                    md: "1fr 1fr",
                                },
                                gap: 2,
                            }}>
                                <Paper variant="outlined" sx={{ p: 2 }}>
                                    <Stack spacing={1.5}>
                                        <Typography component="h2"
                                                    variant="h6">
                                            Nieuwe opname
                                        </Typography>

                                        {reviewRow.newVideoUrl ? (
                                            <Box
                                                component="video"
                                                src={reviewRow.newVideoUrl}
                                                controls
                                                playsInline
                                                preload="metadata"
                                                sx={{
                                                    width: "100%",
                                                    maxHeight: 420,
                                                    bgcolor: "#000",
                                                }}
                                            />
                                        ) : (
                                            <Alert severity="error">
                                                Geen videobestand gekoppeld.
                                            </Alert>
                                        )}
                                    </Stack>
                                </Paper>

                                <Paper variant="outlined" sx={{ p: 2 }}>
                                    <Stack spacing={1.5}>
                                        <Typography component="h2"
                                                    variant="h6">
                                            Video in Signbank
                                        </Typography>

                                        {reviewRow.currentVideos
                                            .filter((video) =>
                                                video.text.trim()
                                            )
                                            .map((video) => (
                                                data.examples ? <ExampleVideo key={video.id} video={video} /> : <EtymologyPlayer
                                                    key={`${video.id}:${video.text}`}
                                                    url={video.text.trim()}
                                                    resolveUrl={
                                                        data.urls.vimeoPreview
                                                    }
                                                />
                                            ))}

                                        {!reviewRow.currentVideos.some(
                                            (video) => video.text.trim()
                                        ) && (
                                            <Typography>
                                                Geen huidige video aanwezig.
                                            </Typography>
                                        )}
                                    </Stack>
                                </Paper>
                            </Box>

                            <Paper variant="outlined" sx={{ p: 2 }}>
                                <Typography component="h2" variant="h6"
                                            sx={{ mb: 1 }}>
                                    Tekst in Signbank
                                </Typography>

                                <Stack spacing={1}>
                                    {reviewRow.currentTexts.map((text) => (
                                        <Typography key={text.id} sx={{
                                            whiteSpace: "pre-wrap",
                                            overflowWrap: "anywhere",
                                        }}>
                                            {text.text || "Lege tekst"}
                                        </Typography>
                                    ))}

                                    {reviewRow.currentTexts.length === 0 && (
                                        <Typography>
                                            Geen tekst aanwezig.
                                        </Typography>
                                    )}
                                </Stack>
                            </Paper>

                            <Paper variant="outlined" sx={{ p: 2 }}>
                                <Typography component="h2" variant="h6"
                                            sx={{ mb: 1 }}>
                                    Gebruikte opnametekst
                                </Typography>

                                <Typography sx={{
                                    whiteSpace: "pre-wrap",
                                    overflowWrap: "anywhere",
                                }}>
                                    {reviewRow.recordingText ||
                                        "Geen opnametekst ingevuld."}
                                </Typography>
                            </Paper>

                            {notice && (
                                <Alert severity="success">
                                    {notice}
                                </Alert>
                            )}

                            {warning && (
                                <Alert severity="warning">
                                    {warning}
                                </Alert>
                            )}

                            {data.canReview &&
                                reviewRow.status === "PENDING" && (
                                    <EtymologyVideoReviewActions
                                        key={reviewRow.id}
                                        row={reviewRow}
                                        csrfToken={data.csrfToken}
                                        busy={reviewBusy}
                                        onBusyChange={changeReviewBusy}
                                        onReviewed={handleReviewed}
                                        onRefresh={refreshList}
                                    />
                                )}
                            {reviewRow.reviewRemarks && (
                                <Alert severity={
                                    reviewRow.status === "REJECTED"
                                        ? "warning"
                                        : "info"
                                }>
                                    {reviewRow.reviewRemarks}
                                </Alert>
                            )}
                        </Stack>
                    )}
                </DialogContent>

                <DialogActions>
                    <Button
                        disabled={reviewBusy}
                        onClick={closeReview}
                    >
                        Sluiten
                    </Button>
                </DialogActions>
            </Dialog>
        </Stack>
    );
}