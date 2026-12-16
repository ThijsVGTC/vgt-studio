import { StudioStack as Stack } from "./recording-layout.jsx";
import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, Link,
    // verwijderd stukje + waarom: de gedeelde tabcomponent importeert deze zelf.
    //     Paper, Stack, Tab, Table, TableBody, TableCell,
    //     TableContainer, TableHead, TableRow, Tabs,
    // verwijderd stukje + waarom: gedeelde MUI 9-uitlijning.
    //     Paper, Stack, Table, TableBody, TableCell,
    Paper,  Table, TableBody, TableCell,
    TableContainer, TableHead, TableRow,
    TextField, Typography, Checkbox,
} from "@mui/material";
import { ExampleVideo } from "./example-pairs.jsx";
import { RecordingHeading, RecordingStatusTabs } from "./recording-layout.jsx";
import { EtymologyPlayer } from "./etymology-pairs.jsx";
import {
    EtymologyRecordingPlanDialog,
} from "./etymology-recording-plan-dialog.jsx";
import { RecordingRemoveButton } from "./recording-remove-button.jsx";
import { EtymologySeriesControls } from "./etymology-series-controls.jsx";

export function EtymologyRecordingList({ dataUrl, listUrl }) {
    const [planningRow, setPlanningRow] = useState(null);
    const [planNotice, setPlanNotice] = useState("");
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState(1);
    const [retry, setRetry] = useState(0);
    const [seriesSelection, setSeriesSelection] = useState(() => new Set());
    const loadMoreRef = useRef(null);

    useEffect(() => {
        const controller = new AbortController();
        const target = new URL(dataUrl, window.location.href);
        target.search = window.location.search;
        target.searchParams.set("page", String(page));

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
                        // verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                        //                         "Etymologieopnames ophalen mislukt. " +
                        "Opnames ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!Array.isArray(result.rows)) {
                    throw new Error("Onvolledige lijstgegevens ontvangen.");
                }

                if (controller.signal.aborted) return;

                setData((previous) => {
                    if (!previous || page === 1) return result;

                    const rows = new Map(
                        previous.rows.map((row) => [row.id, row])
                    );

                    for (const row of result.rows) {
                        rows.set(row.id, row);
                    }

                    return {
                        ...result,
                        rows: [...rows.values()],
                    };
                });
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setError(
                        failure.message || "Opnames ophalen mislukt."
                    );
                }
            } finally {
                if (!controller.signal.aborted) setLoading(false);
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, page, retry]);

    useEffect(() => {
        const target = loadMoreRef.current;

        if (
            !target || !data || loading || error ||
            data.page >= data.pageCount ||
            !("IntersectionObserver" in window)
        ) {
            return;
        }

        const observer = new IntersectionObserver(
            ([entry]) => {
                if (entry.isIntersecting) setPage(data.page + 1);
            },
            { rootMargin: "400px" }
        );

        observer.observe(target);
        return () => observer.disconnect();
    }, [data, loading, error]);

    const seriesEligibleRows = (data?.rows ?? []).filter(
        (row) => ["UNPLANNED", "PLANNED"].includes(row.status)
            && !row.sourceMissing
    );

    const selectedRecordingIds = (data?.rows ?? [])
        .filter((row) => seriesSelection.has(row.id))
        .map((row) => row.id);

    const allSeriesSelected = seriesEligibleRows.length > 0 &&
        seriesEligibleRows.every((row) => seriesSelection.has(row.id));

    function toggleSeriesRecording(id) {
        setSeriesSelection((current) => {
            const next = new Set(current);
            if (next.has(id)) {
                next.delete(id);
            } else if (next.size < 500) {
                next.add(id);
            }
            return next;
        });
    }

    function toggleAllSeriesRecordings() {
        setSeriesSelection(
            allSeriesSelected
                ? new Set()
                : new Set(seriesEligibleRows.slice(0, 500).map((row) => row.id))
        );
    }

    function changeTab(tab) {
        const target = new URL(listUrl, window.location.href);
        target.search = window.location.search;
        target.searchParams.set("tab", tab);
        target.searchParams.delete("page");
        window.location.assign(target.href);
    }

    function search(event) {
        event.preventDefault();

        const fields = new FormData(event.currentTarget);
        const target = new URL(listUrl, window.location.href);
        const query = String(fields.get("q") || "").trim();

        target.searchParams.set("tab", data.tab);
        if (query) target.searchParams.set("q", query);

        window.location.assign(target.href);
    }

    if (!data) {
        return error ? (
            <Alert severity="error"
                action={
                    <Button color="inherit"
                        onClick={() => setRetry((value) => value + 1)}>
                        Opnieuw
                    </Button>
                }>
                {error}
            </Alert>
        ) : (
            <Stack direction="row" spacing={2} alignItems="center"
                   role="status" sx={{ py: 3 }}>
                <CircularProgress size={24} />
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                <Typography>Etymologieopnames laden…</Typography>
                */}
                <Typography>Opnames laden…</Typography>
            </Stack>
        );
    }

    return (
        <Stack spacing={2}>
            {/* verwijderd stukje + waarom: gebruik de gedeelde kop en statustabs voor de drie opnamelijsten.
            <Stack direction="row" useFlexGap flexWrap="wrap"
                   justifyContent="space-between"
                   alignItems="center" spacing={1}>
                <Typography component="h1" variant="h4" fontWeight={700}>
                     verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    Opnames Etymologie

                    Opnames {data.examples ? "Voorbeeldzin" : "Etymologie"}
                </Typography>
                <Typography variant="body2">
                    <strong>{data.filteredCount} resultaten</strong>
                    {" / "}{data.totalCount} totaal
                </Typography>
            </Stack>

            <Paper variant="outlined">
                <Tabs
                    value={data.tab}
                    onChange={(_, value) => changeTab(value)}
                    variant="scrollable"
                    scrollButtons="auto"
                    // verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                    //                     aria-label="Status etymologieopnames"
                    aria-label="Opnamestatus"
                >
                    {data.tabs.map((tab) => (
                        <Tab key={tab.value} value={tab.value}
                             label={`${tab.label} (${tab.count})`}
                             sx={{ textTransform: "none" }} />
                    ))}
                </Tabs>
            </Paper>
            */}
            <RecordingHeading data={data} kind={data.examples ? "Voorbeeldzin" : "Etymologie"} />
            <RecordingStatusTabs data={data} loading={loading} onChange={changeTab} />

            <Paper className="studio-filters" component="form" variant="outlined"
                   onSubmit={search} sx={{ p: 1.5 }}>
                <Stack direction="row" useFlexGap flexWrap="wrap"
                       spacing={1} alignItems="center">
                    <TextField
                        size="small"
                        type="search"
                        name="q"
                        label="Zoeken"
                        placeholder="Gloss, ID, tekst of naam…"
                        defaultValue={data.query}
                    />
                    <Button type="submit" variant="contained"
                            disableElevation>
                        Zoeken
                    </Button>
                    <Button href={listUrl}>Wissen</Button>
                </Stack>
            </Paper>
                        {planNotice && (
                <Alert severity="success">{planNotice}</Alert>
            )}
            {data.canEdit && (
                <EtymologySeriesControls
                    data={data}
                    selectedIds={selectedRecordingIds}
                    loading={loading}
                    onClearSelection={() => setSeriesSelection(new Set())}
                />
            )}
            <TableContainer component={Paper} variant="outlined">
                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                <Table aria-label="Etymologieopnames"
                */}
                <Table aria-label="Opnames"
                       sx={{ minWidth: 1100 }}>
                    <TableHead>
                        <TableRow>
                            {data.canEdit && (
                                <TableCell padding="checkbox">
                                    <Checkbox
                                        checked={allSeriesSelected}
                                        indeterminate={selectedRecordingIds.length > 0 && !allSeriesSelected}
                                        disabled={loading || seriesEligibleRows.length === 0}
                                        onChange={toggleAllSeriesRecordings}
                                        slotProps={{
                                            input: { "aria-label": "Geladen opnames selecteren, maximaal 500" },
                                        }}
                                    />
                                </TableCell>
                            )}

                            <TableCell>Gloss / paar</TableCell>
                            <TableCell>Bestaande video</TableCell>
                            <TableCell>Opnametekst</TableCell>
                            <TableCell>Wie opname?</TableCell>
                            <TableCell>Opnamedatum</TableCell>
                            <TableCell>Status</TableCell>
                            <TableCell>Opmerkingen</TableCell>
                            <TableCell>Actie</TableCell>
                        </TableRow>
                    </TableHead>

                    <TableBody>
                        {data.rows.map((row) => (
                            <TableRow key={row.id} hover
                                sx={{ "& > td": { verticalAlign: "top" } }}>
                                                                    {data.canEdit && (
                                    <TableCell padding="checkbox">
                                        <Checkbox
                                            checked={seriesSelection.has(row.id)}
                                            disabled={
                                                loading ||
                                                row.sourceMissing ||
                                                !["UNPLANNED", "PLANNED"].includes(row.status) ||
                                                (seriesSelection.size >= 500 && !seriesSelection.has(row.id))
                                            }
                                            onChange={() => toggleSeriesRecording(row.id)}
                                            slotProps={{
                                                input: { "aria-label": `${row.gloss}, paar ${row.pairNumber} selecteren` },
                                            }}
                                        />
                                    </TableCell>
                                )}

                                <TableCell sx={{ minWidth: 170 }}>
                                    <Stack spacing={0.75}>
                                        <Link href={row.detailUrl}
                                              fontWeight={700}>
                                            {row.gloss || "Zonder gloss"}
                                        </Link>
                                        <Typography variant="caption">
                                            Signbank-ID: {row.signbankId}
                                        </Typography>
                                        <Typography variant="caption">
                                            Paar: {row.pairNumber ?? "Nieuw"}
                                        </Typography>
                                        <Link href={row.etymologyUrl}
                                              variant="body2">
                                            {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                                            Bekijk etymologie
                                            */}
                                            {data.examples ? "Bekijk voorbeeldzinnen" : "Bekijk etymologie"}
                                        </Link>
                                        {row.filename && <Typography component="code" variant="caption"
                                            sx={{ overflowWrap: "anywhere", userSelect: "all" }}>{row.filename}</Typography>}
                                        {row.sourceMissing && (
                                            <Alert severity="warning">
                                                {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                                                Dit paar is niet gevonden
                                                */}
                                                Dit paar is gewijzigd of ontbreekt
                                                in Signbank.
                                            </Alert>
                                        )}
                                    </Stack>
                                </TableCell>

                                <TableCell sx={{ width: 300, minWidth: 260 }}>
                                    <Stack spacing={1}>
                                        {row.videos.length === 0 && "Geen video"}
                                        {row.videos.map((video) => (
                                            video.text.trim() ? (
                                                data.examples ? <ExampleVideo key={video.id} video={video} /> : <EtymologyPlayer
                                                    key={video.id}
                                                    url={video.text.trim()}
                                                    resolveUrl={data.urls.vimeoPreview}
                                                />
                                            ) : (
                                                <Typography key={video.id}
                                                            variant="body2">
                                                    Lege videoverwijzing
                                                </Typography>
                                            )
                                        ))}
                                    </Stack>
                                </TableCell>

                                <TableCell sx={{ minWidth: 240, maxWidth: 420 }}>
                                    <Typography variant="body2"
                                        sx={{
                                            whiteSpace: "pre-wrap",
                                            overflowWrap: "anywhere",
                                        }}>
                                        {row.text || "Geen opnametekst"}
                                    </Typography>
                                </TableCell>

                                <TableCell>
                                    {row.recordingBy || "—"}
                                </TableCell>
                                <TableCell sx={{ whiteSpace: "nowrap" }}>
                                    {row.recordingDate || "—"}
                                </TableCell>
                                <TableCell>
                                    <Chip label={row.statusLabel}
                                          variant="outlined" size="small" />
                                </TableCell>
                                <TableCell sx={{ minWidth: 180 }}>
                                    <Typography variant="body2"
                                        sx={{
                                            whiteSpace: "pre-wrap",
                                            overflowWrap: "anywhere",
                                        }}>
                                        {row.remarks || "—"}
                                    </Typography>
                                </TableCell>
                                <TableCell>
                                    {data.canEdit && (
                                        <Stack spacing={1}>
                                            <Button
                                                variant="contained"
                                                size="small"
                                                disableElevation
                                                href={row.recordingUrl}
                                                disabled={
                                                    loading ||
                                                    row.sourceMissing ||
                                                    !["UNPLANNED", "PLANNED"]
                                                        .includes(row.status)
                                                }
                                                sx={{ textTransform: "none" }}
                                            >
                                                Opnemen / uploaden
                                            </Button>

                                            <Button
                                                variant="outlined"
                                                size="small"
                                                disabled={
                                                    loading ||
                                                    !["UNPLANNED", "PLANNED"]
                                                        .includes(row.status)
                                                }
                                                onClick={() =>
                                                    setPlanningRow(row)
                                                }
                                                sx={{ textTransform: "none" }}
                                            >
                                                Planning wijzigen
                                            </Button>
                                            <RecordingRemoveButton
                                                row={row}
                                                csrfToken={data.csrfToken}
                                                disabled={loading}
                                                onRemoved={() => {
                                                    setSeriesSelection(new Set());
                                                    setPage(1);
                                                    setRetry((value) => value + 1);
                                                }}
                                            />
                                        </Stack>
                                    )}
                                </TableCell>
                            </TableRow>
                        ))}

                        {data.rows.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={data.canEdit ? 9 : 8}>
                                    {/* verwijderd stukje + waarom: dezelfde component ondersteunt beide soorten opnames.
                                    Geen etymologieopnames gevonden.
                                    */}
                                    Geen opnames gevonden.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </TableContainer>

            {error && (
                <Alert severity="error"
                    action={
                        <Button color="inherit"
                            onClick={() => setRetry((value) => value + 1)}>
                            Opnieuw
                        </Button>
                    }>
                    {error}
                </Alert>
            )}

            <Box ref={loadMoreRef}
                 sx={{ display: "flex", justifyContent: "center", py: 2 }}>
                {loading ? (
                    <CircularProgress size={24} aria-label="Meer opnames laden" />
                ) : data.page < data.pageCount ? (
                    !error && (
                        <Button onClick={() => setPage(data.page + 1)}>
                            Meer laden
                        </Button>
                    )
                ) : (
                    <Typography variant="body2" color="text.secondary">
                        Alle resultaten geladen
                    </Typography>
                )}
            </Box>
            {planningRow && (
                <EtymologyRecordingPlanDialog
                    key={planningRow.id}
                    row={planningRow}
                    csrfToken={data.csrfToken}
                    onClose={() => setPlanningRow(null)}
                    onSaved={(message) => {
                        setPlanningRow(null);
                        setPlanNotice(message);
                        setPage(1);
                        setRetry((value) => value + 1);
                    }}
                />
            )}
        </Stack>
    );
}
