import { StudioStack as Stack } from "./recording-layout.jsx";
import React, { useEffect, useRef, useState } from "react";
import { EtymologyVideoReviewActions } from "./etymology-video-review-actions.jsx";
import {
    Alert, Box, Button, Chip, CircularProgress, Dialog,
    DialogActions, DialogContent, DialogTitle, Link,
    // verwijderd stukje + waarom: gedeelde MUI 9-uitlijning.
    //     Pagination, Paper, Stack, Tab, Table, TableBody,
    Pagination, Paper,  Tab, Table, TableBody,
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
    const [startRequested, setStartRequested] = useState(false);
    useEffect(() => {
        if (startRequested && data && !loading) {
            setStartRequested(false);
            handleReviewed({ message: "Videocontrole gestart." }, true);
        }
    }, [startRequested, data, loading]);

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

    // verwijderd stukje + waarom: ook vanuit een andere statustab de eerste wachtende video kunnen openen.
    //     async function handleReviewed(result) {
    // Start en vervolg gebruiken dezelfde actuele wachtlijst met de actieve zoekterm.
    async function reopen(row) {
        if (reviewBusyRef.current || !row.reopenUrl) return;
        changeReviewBusy(true);
        try {
            const response = await fetch(row.reopenUrl, {
                method: "POST", headers: { "X-CSRFToken": data.csrfToken },
                body: new URLSearchParams({ expected_updated_at: row.updatedAt }),
            });
            const result = await response.json();
            if (!response.ok || !result.ok) throw new Error(result.error || "Heropenen mislukt.");
            await handleReviewed(result);
        } catch (failure) {
            setError(failure.message);
        } finally {
            changeReviewBusy(false);
        }
    }

    async function handleReviewed(result, starting = false) {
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

            // verwijderd stukje + waarom: zoek ook op volgende pagina’s als bestanden ontbreken.
            //             const response = await fetch(target.href, {
            //                 credentials: "same-origin",
            //                 cache: "no-store",
            //                 headers: { Accept: "application/json" },
            //             });
            //
            //             if (
            //                 !response.ok ||
            //                 response.redirected ||
            //                 !response.headers.get("content-type")
            //                     ?.includes("application/json")
            //             ) {
            //                 throw new Error("Volgende video ophalen mislukt.");
            //             }
            //
            //             const next = await response.json();
            //
            //             if (
            //                 !Array.isArray(next.rows) ||
            //                 next.status !== "PENDING" ||
            //                 next.rows.some((row) => row.status !== "PENDING")
            //             ) {
            //                 throw new Error("Onvolledige wachtlijst ontvangen.");
            //             }
            let next;
            for (;;) {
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

                next = await response.json();

                if (
                    !Array.isArray(next.rows) ||
                    next.status !== "PENDING" ||
                    next.rows.some((row) => row.status !== "PENDING")
                ) {
                    throw new Error("Onvolledige wachtlijst ontvangen.");
                }
                if (next.rows.some(row => row.canApprove || row.canReject)
                    || !Number.isInteger(next.page) || !(next.page < next.pageCount)
                    || next.page !== Number(target.searchParams.get("page"))) break;
                target.searchParams.set("page", String(next.page + 1));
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
            // verwijderd stukje + waarom: ontbrekende videobestanden mogen de volgende controle niet blokkeren.
            //             setReviewRow(next.rows[0] || null);
            const first = next.rows.find(row => row.canApprove || row.canReject);
            setReviewRow(first || null);
            if (!first && next.rows.length) {
                setWarning("De video's op deze pagina kunnen niet worden beoordeeld. Controleer de bestanden en koppelingen.");
            }

            if (next.rows.length === 0) {
                setNotice(
                    (result.message || "Beoordeling opgeslagen.") +
                    " Geen wachtende video's meer binnen deze zoekopdracht."
                );
            }
        } catch {
            setError(
                // verwijderd stukje + waarom: bij starten is nog geen beoordeling opgeslagen.
                //                 "De beoordeling is opgeslagen, maar de volgende video " +
                //                 "kon niet worden opgehaald. Klik op Vernieuwen."
                starting ? "Wachtlijst laden mislukt. Klik op Vernieuwen." :
                    "De beoordeling is opgeslagen. Klik op Vernieuwen voor de volgende video."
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
                    // Oude snelkoppelingen openen hetzelfde venster als Bekijken of Starten.
                    const direct = target.searchParams.get("item");
                    const start = target.searchParams.get("start") === "1";
                    if (direct || start) {
                        const clean = new URL(listUrl, window.location.href);
                        clean.searchParams.set("status", result.status);
                        clean.searchParams.set("page", result.page);
                        if (result.query) clean.searchParams.set("q", result.query);
                        window.history.replaceState(window.history.state, "", clean.href);
                        if (direct) {
                            const row = result.rows.find(item => String(item.id) === direct);
                            if (row) setReviewRow(row);
                            else setWarning("Deze video staat niet meer in de controlelijst.");
                        } else {
                            setStartRequested(true);
                        }
                    }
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

            // verwijderd stukje + waarom: blokkeer enkel navigatie en houd het venster zichtbaar tijdens opslaan.
            //             if (reviewBusyRef.current) return;
            //     function changeParam(key, value) {
    function changeParam(key, value) {
        if (reviewBusyRef.current) return;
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

    const kind = data.glossReview ? "Gebaar" : data.examples ? "Voorbeeldzin" : "Etymologie";
    const pending = data.tabs.find(tab => tab.value === "PENDING")?.count || 0;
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
                    {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                    Videocontrole {data.examples ? "Voorbeeldzin" : "Etymologie"}
                    */}
                    Videocontrole {kind}
                </Typography>

                {/* verwijderd stukje + waarom: laat de nieuwe startknop op kleine schermen doorlopen.
                <Stack direction="row" spacing={1}
                       alignItems="center">
                    <Typography variant="body2">
                */}
                <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap"
                       alignItems="center">
                    <Typography variant="body2">
                        {data.filteredCount} video’s
                    </Typography>

                    {data.canReview && <Button variant="contained" disableElevation
                        disabled={loading || reviewBusy || !pending}
                        onClick={() => handleReviewed({ message: "Videocontrole gestart." }, true)}>
                        Videocontrole starten ({pending})
                    </Button>}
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
                        {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                        {data.examples ? "Voorbeeldzinopnames" : "Etymologieopnames"}
                        */}
                        Opnames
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
                    {/* verwijderd stukje + waarom: toon bijzondere verwerkingsstatussen zodra er items in staan.
                    {data.tabs.map((tab) => (
                    */}
                    {data.tabs.filter(tab => tab.count || tab.value === data.status ||
                        !["PROCESSING", "CHECK_REQUIRED"].includes(tab.value)).map((tab) => (
                        <Tab
                            key={tab.value}
                            value={tab.value}
                            label={`${tab.label} (${tab.count})`}
                            sx={{ textTransform: "none" }}
                        />
                    ))}
                </Tabs>
            </Paper>

            <Paper className="studio-filters" component="form" variant="outlined"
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
                            {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                            <TableCell>Gloss / paar</TableCell>
                            */}
                            {/* verwijderd stukje + waarom: dezelfde kolommen voor alle soorten.
                            <TableCell>{data.glossReview ? "Gloss" : "Gloss / paar"}</TableCell>
                            */}
                            <TableCell>{"Gloss / paar"}</TableCell>
                            <TableCell>Status</TableCell>
                            {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                            <TableCell>Ingediend door</TableCell>
                            */}
                            {/* verwijderd stukje + waarom: dezelfde kolommen voor alle soorten.
                            <TableCell>{data.glossReview ? "Wie opname?" : "Ingediend door"}</TableCell>
                            */}
                            <TableCell>{"Ingediend door"}</TableCell>
                            {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                            <TableCell>Ingediend op</TableCell>
                            */}
                            {/* verwijderd stukje + waarom: dezelfde kolommen voor alle soorten.
                            <TableCell>{data.glossReview ? "Opnamedatum" : "Ingediend op"}</TableCell>
                            */}
                            <TableCell>{"Ingediend op"}</TableCell>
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
                                            {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                                            Paar: {row.pairNumber}
                                            */}
                                            {!data.glossReview && `Paar: ${row.pairNumber}`}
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
                                    {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                                    {row.uploadedBy || "—"}
                                    */}
                                    {/* verwijderd stukje + waarom: dezelfde kolommen voor alle soorten.
                                    {row.recordingBy || row.uploadedBy || "—"}
                                    */}
                                    {row.uploadedBy || "—"}
                                </TableCell>

                                <TableCell sx={{
                                    whiteSpace: "nowrap",
                                }}>
                                    {/* verwijderd stukje + waarom: de oude gebarenregistratie bewaart geen uploadtijd.
                                    {dateFormat.format(
                                        new Date(row.uploadedAt)
                                    )}
                                    */}
                                    {row.uploadedAt ? dateFormat.format(new Date(row.uploadedAt))
                                        // verwijderd stukje + waarom: de opnamedatum is niet de indiendatum.
                                        //                                         : row.recordingDate || "—"}
                                        : "—"}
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
                                    {row.reopenUrl && <Button disabled={loading || reviewBusy}
                                        onClick={() => reopen(row)}>Heropenen</Button>}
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
                // verwijderd stukje + waarom: de sluitfunctie controleert zelf of opslaan bezig is.
                //                 disableEscapeKeyDown={reviewBusy}

                fullWidth
                maxWidth="lg"
            >
                <DialogTitle>
                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    {reviewRow?.gloss || "Etymologie"}
                    */}
                    {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                    {reviewRow?.gloss || (data.examples ? "Voorbeeldzin" : "Etymologie")}
                    */}
                    {reviewRow?.gloss || kind}
                    {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                    {" — paar "}{reviewRow?.pairNumber}
                    */}
                    {!data.glossReview && ` — paar ${reviewRow?.pairNumber}`}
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

                            {/* verwijderd stukje + waarom: toon Signbank-details onder de vergelijking, zodat de video’s gelijk staan.
                            {data.glossReview && <Stack spacing={1}>
                                {reviewRow.detailUrl && <Link href={reviewRow.detailUrl} target="_blank" rel="noopener">
                                    Gebaar bekijken en bewerken in Signbank
                                </Link>}
                                {reviewRow.labels && <Typography>{reviewRow.labels}</Typography>}
                                {reviewRow.signInfo && <Typography>{reviewRow.signInfo}</Typography>}
                            </Stack>}
                            */}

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
                                                /* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                                                data.examples ? <ExampleVideo key={video.id} video={video} /> : <EtymologyPlayer
                                                */
                                                (data.examples || data.glossReview) ? <ExampleVideo key={video.id} video={video} /> : <EtymologyPlayer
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
                                    {/* verwijderd stukje + waarom: de gedeelde controle ondersteunt ook gebaren.
                                    Gebruikte opnametekst
                                    */}
                                    {data.glossReview ? "Opmerkingen bij de opname" : "Gebruikte opnametekst"}
                                </Typography>

                                <Typography sx={{
                                    whiteSpace: "pre-wrap",
                                    overflowWrap: "anywhere",
                                }}>
                                    {reviewRow.recordingText ||
                                        "Geen opnametekst ingevuld."}
                                </Typography>
                            </Paper>

                            {data.glossReview && <Stack spacing={1}>
                                <Typography>Opname door {reviewRow.recordingBy || "—"} · {reviewRow.recordingDate || "—"}</Typography>
                                {reviewRow.detailUrl && <Link href={reviewRow.detailUrl} target="_blank" rel="noopener">
                                    Gebaar bekijken en bewerken in Signbank
                                </Link>}
                                {reviewRow.labels && <Typography>{reviewRow.labels}</Typography>}
                                {reviewRow.signInfo && <Typography>{reviewRow.signInfo}</Typography>}
                            </Stack>}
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