import { StudioStack as Stack } from "./recording-layout.jsx";
import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, Link,
    // verwijderd stukje + waarom: gedeelde MUI 9-uitlijning.
    //     MenuItem, Paper, Stack, Table, Checkbox,
    MenuItem, Paper,  Table, Checkbox,
    TableBody, TableCell, TableContainer, TableHead,
    TableRow, TableSortLabel, TextField, Typography,
    Dialog, DialogTitle, DialogContent, DialogActions,
} from "@mui/material";
import {
    EtymologyPlayer,
    EtymologyPairs,
} from "./etymology-pairs.jsx";
import { ExamplePairs, ExampleVideo } from "./example-pairs.jsx";
import { EtymologyStatusEditor } from "./etymology-status-editor.jsx";

const numberFormat = new Intl.NumberFormat("nl-BE");

function FilterSelect({ name, label, value, options }) {
    return (
        <TextField
            select
            size="small"
            name={name}
            label={label}
            defaultValue={value}
            sx={{ minWidth: 180 }}
        >
            {options.map(([value, text]) => (
                <MenuItem key={value} value={value}>
                    {text}
                </MenuItem>
            ))}
        </TextField>
    );
}

// verwijderd stukje + waarom: hergebruik tabel, filters, selectie en paginering.
// export function EtymologyList({ dataUrl, listUrl }) {
export function EtymologyList({ dataUrl, listUrl, examples = false }) {
    const title = examples ? "Voorbeeldzinnen" : "Etymologie";
    const Editor = examples ? ExamplePairs : EtymologyPairs;
    const [selected, setSelected] = useState(() => new Set());
    const [addingRecordings, setAddingRecordings] = useState(false);
    const [recordingNotice, setRecordingNotice] = useState(null);
    const addingRecordingsRef = useRef(false);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [retry, setRetry] = useState(0);
    const [loading, setLoading] = useState(true);
    const [requestedPage, setRequestedPage] = useState(() => {
        const value = Number(
            new URLSearchParams(window.location.search).get("page")
        );
        return Number.isInteger(value) && value > 0 ? value : 1;
    });
    const [editingRow, setEditingRow] = useState(null);
    const [editBusy, setEditBusy] = useState(false);
    const [editChanged, setEditChanged] = useState(false);

    const firstPage = useRef(requestedPage);
    const loadMoreRef = useRef(null);

    useEffect(() => {
        const controller = new AbortController();
        const target = new URL(dataUrl, window.location.href);
        target.search = window.location.search;
        target.searchParams.set("page", String(requestedPage));

        setError("");
        setLoading(true);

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
                        // verwijderd stukje + waarom: gedeelde foutmelding.
                        //                         "Etymologie ophalen mislukt. " +
                        "Gegevens ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!Array.isArray(result.rows)) {
                    throw new Error("Onvolledige lijstgegevens ontvangen.");
                }

                if (controller.signal.aborted) return;

                setData((previous) => {
                    if (!previous || requestedPage === firstPage.current) {
                        return result;
                    }

                    const rows = new Map(
                        previous.rows.map((row) => [
                            `${row.signbank_id}:${row.pair_number}`,
                            row,
                        ])
                    );

                    for (const row of result.rows) {
                        rows.set(
                            `${row.signbank_id}:${row.pair_number}`,
                            row
                        );
                    }

                    return {
                        ...result,
                        rows: [...rows.values()],
                    };
                });
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setError(
                        // verwijderd stukje + waarom: gedeelde foutmelding.
                        //                         failure.message || "Etymologie ophalen mislukt."
                        failure.message || "Gegevens ophalen mislukt."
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
    }, [dataUrl, requestedPage, retry]);

    useEffect(() => {
        const target = loadMoreRef.current;

        if (
            !target ||
            !data ||
            loading ||
            error ||
            data.page >= data.pageCount ||
            !("IntersectionObserver" in window)
        ) {
            return;
        }

        const observer = new IntersectionObserver(
            ([entry]) => {
                if (entry.isIntersecting) {
                    setRequestedPage(data.page + 1);
                }
            },
            { rootMargin: "400px" }
        );

        observer.observe(target);
        return () => observer.disconnect();
    }, [data, loading, error]);

    useEffect(() => {
        const controller = new AbortController();
        const target = new URL(dataUrl, window.location.href);
        target.search = window.location.search;

        setError("");
        setData(null);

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
                        // verwijderd stukje + waarom: gedeelde foutmelding.
                        //                         "Etymologie ophalen mislukt. " +
                        "Gegevens ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!Array.isArray(result.rows)) {
                    throw new Error("Onvolledige lijstgegevens ontvangen.");
                }

                if (!controller.signal.aborted) {
                    setData(result);
                }
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setError(
                        // verwijderd stukje + waarom: gedeelde foutmelding.
                        //                         failure.message || "Etymologie ophalen mislukt."
                        failure.message || "Gegevens ophalen mislukt."
                    );
                }
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

        function rowKey(row) {
        return `${row.signbank_id}:${row.pair_number}`;
    }

    function canSelect(row) {
        return (
            row.can_open_gloss &&
            !row.ambiguous &&
            row.status !== "QUEUED"
        );
    }

    const selectableRows = (data?.rows ?? []).filter(canSelect);
    const selectedRows = (data?.rows ?? []).filter(
        (row) => selected.has(rowKey(row))
    );

    const allSelected = selectableRows.length > 0 &&
        selectableRows.every((row) => selected.has(rowKey(row)));

    function toggleSelection(row) {
        const key = rowKey(row);

        setSelected((current) => {
            const next = new Set(current);

            if (next.has(key)) {
                next.delete(key);
            } else if (next.size < 500) {
                next.add(key);
            }

            return next;
        });
    }

    function toggleAll() {
        setSelected(
            allSelected
                ? new Set()
                : new Set(
                    selectableRows.slice(0, 500).map(rowKey)
                )
        );
    }

    async function addToRecordings() {
        if (!selectedRows.length || addingRecordingsRef.current) return;

        addingRecordingsRef.current = true;
        setAddingRecordings(true);
        setRecordingNotice(null);

        try {
            const body = new URLSearchParams({
                pairs: JSON.stringify(
                    selectedRows.map((row) => ({
                        signbank_id: row.signbank_id,
                        pair_number: row.pair_number,
                    }))
                ),
            });

            const response = await fetch(data.urls.addRecordings, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": data.csrfToken,
                },
                body,
            });

            if (
                !response.headers.get("content-type")
                    ?.includes("application/json")
            ) {
                throw new Error(
                    "Geen bevestiging ontvangen. Vernieuw de lijst " +
                    "om te controleren of de paren zijn toegevoegd."
                );
            }

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(
                    result.error || "Toevoegen aan opnames mislukt."
                );
            }

            setRecordingNotice({
                severity: "success",
                text: result.message,
            });
            setSelected(new Set());

            // Herlaad vanaf de eerste geladen pagina.
            setRequestedPage(firstPage.current);
            setRetry((value) => value + 1);
        } catch (failure) {
            setRecordingNotice({
                severity: "error",
                text: failure.message || "Toevoegen mislukt.",
            });
        } finally {
            addingRecordingsRef.current = false;
            setAddingRecordings(false);
        }
    }

    function openEditor(row) {
        setEditChanged(false);
        setEditBusy(false);
        setEditingRow(row);
    }

    function closeEditor() {
        if (editBusy) return;

        if (editChanged) {
            window.location.reload();
        } else {
            setEditingRow(null);
        }
    }

    function changeSort(field) {
        const target = new URL(listUrl, window.location.href);
        target.search = window.location.search;
        target.searchParams.set("sort", field);
        target.searchParams.set(
            "dir",
            data.sort === field && data.direction === "asc"
                ? "desc"
                : "asc"
        );
        target.searchParams.delete("page");
        window.location.assign(target.href);
    }

    function applyFilters(event) {
        event.preventDefault();

        const target = new URL(listUrl, window.location.href);
        const fields = new FormData(event.currentTarget);

        for (const [key, value] of fields.entries()) {
            const text = String(value).trim();
            if (text) target.searchParams.set(key, text);
        }

        target.searchParams.set("sort", data.sort);
        target.searchParams.set("dir", data.direction);
        target.searchParams.delete("page");

        window.location.assign(target.href);
    }

    function sortHeading(field, label) {
        return (
            <TableSortLabel
                active={data.sort === field}
                direction={data.sort === field ? data.direction : "asc"}
                onClick={() => changeSort(field)}
            >
                {label}
            </TableSortLabel>
        );
    }

    if (error && !data) {
        return (
            <Alert
                severity="error"
                action={
                    <Button
                        color="inherit"
                        onClick={() => setRetry((value) => value + 1)}
                    >
                        Opnieuw
                    </Button>
                }
            >
                {error}
            </Alert>
        );
    }

    if (!data) {
        return (
            <Stack direction="row" spacing={2} alignItems="center"
                   role="status" sx={{ py: 3 }}>
                <CircularProgress size={24} />
                {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                <Typography>Etymologie laden…</Typography>
                */}
                <Typography>{title} laden…</Typography>
            </Stack>
        );
    }

    return (
        <Stack spacing={2}>
            <Stack direction="row" useFlexGap flexWrap="wrap"
                   alignItems="center" justifyContent="space-between"
                   spacing={1}>
                <Typography component="h1" variant="h4" fontWeight={700}>
                    {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                    Etymologie

                    */}
                    {title}
                </Typography>

                <Typography variant="body2">
                    <strong>
                        {numberFormat.format(data.filteredCount)} resultaten
                    </strong>
                    {" / "}{numberFormat.format(data.totalCount)} totaal
                </Typography>
            </Stack>

            <Paper className="studio-filters" component="form" variant="outlined"
                   onSubmit={applyFilters} sx={{ p: 1.5 }}>
                <Stack direction="row" useFlexGap flexWrap="wrap"
                       spacing={1} alignItems="center">
                    <TextField
                        size="small"
                        type="search"
                        name="q"
                        label="Zoeken"
                        placeholder="Gloss, ID of tekst…"
                        defaultValue={data.filters.q}
                    />

                    <FilterSelect
                        name="status"
                        label="Status"
                        value={data.filters.status}
                        options={[
                            ["", "Alle statussen"],
                            ...data.statusChoices.map(
                                ({ value, label }) => [value, label]
                            ),
                            // verwijderd stukje + waarom: de status volgt de aanwezige inhoud.
                            //                             ["unclassified", "Nog niet ingedeeld"],
                            ["unclassified", examples ? "Onvolledig" : "Nog niet ingedeeld"],
                        ]}
                    />

                    <FilterSelect
                        name="content"
                        label="Inhoud"
                        value={data.filters.content}
                        options={[
                            ["", "Alle inhoud"],
                            ["both", "Video en tekst"],
                            ["video", "Alleen video"],
                            ["text", "Alleen tekst"],
                        ]}
                    />

                    <FilterSelect
                        name="publication"
                        label="Gepubliceerd"
                        value={data.filters.publication}
                        options={[
                            ["", "Alles"],
                            ["yes", "Ja"],
                            ["no", "Nee"],
                        ]}
                    />

                    <Button type="submit" variant="contained"
                            disableElevation sx={{ textTransform: "none" }}>
                        Filteren
                    </Button>

                    <Button href={listUrl} sx={{ textTransform: "none" }}>
                        Wissen
                    </Button>
                </Stack>
            </Paper>

                        {recordingNotice && (
                <Alert severity={recordingNotice.severity}>
                    {recordingNotice.text}
                </Alert>
            )}

            {data.canEdit && (
                <Stack direction="row" useFlexGap flexWrap="wrap"
                       spacing={1} alignItems="center">
                    <Typography variant="body2">
                        <strong>{selectedRows.length}</strong> geselecteerd
                    </Typography>

                    <Button
                        variant="contained"
                        disableElevation
                        disabled={
                            loading ||
                            addingRecordings ||
                            selectedRows.length === 0
                        }
                        onClick={addToRecordings}
                        sx={{ textTransform: "none" }}
                    >
                        {addingRecordings
                            ? "Toevoegen…"
                            // verwijderd stukje + waarom: selecties gaan naar de juiste opnamelijst.
                            //                             : "Toevoegen aan etymologieopnames"}
                            : examples ? "Toevoegen aan voorbeeldzinopnames" : "Toevoegen aan etymologieopnames"}
                    </Button>

                    <Button
                        disabled={addingRecordings || selected.size === 0}
                        onClick={() => setSelected(new Set())}
                    >
                        Selectie wissen
                    </Button>

                    <Typography variant="caption" color="text.secondary">
                        Maximaal 500 paren per keer.
                    </Typography>
                </Stack>
            )}

            <TableContainer component={Paper} variant="outlined">
                {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                <Table aria-label="Etymologieparen" sx={{ minWidth: 1000 }}>
                */}
                <Table aria-label={title} sx={{ minWidth: 1000 }}>
                    <TableHead>
                        <TableRow>
                            {data.canEdit && <TableCell padding="checkbox" aria-label="Selecteren" />}
                            <TableCell>Video</TableCell>
                            {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                            <TableCell>Tekst</TableCell>
                            */}
                            <TableCell>{examples ? "Nederlandse vertaling" : "Tekst"}</TableCell>
                            <TableCell>
                                {sortHeading("gloss", "Gelinkte gloss")}
                            </TableCell>
                            <TableCell>
                                {sortHeading("status", "Status")}
                            </TableCell>
                            <TableCell>Gepubliceerd</TableCell>
                            <TableCell>Actie</TableCell>
                        </TableRow>
                    </TableHead>

                    <TableBody>
                        {data.rows.map((row) => (
                            <TableRow
                                key={`${row.signbank_id}:${row.pair_number}`}
                                hover
                                sx={{ "& > td": { verticalAlign: "top" } }}
                            >
                                {data.canEdit && (
                                    <TableCell padding="checkbox">
                                        <Checkbox
                                            checked={selected.has(rowKey(row))}
                                            disabled={
                                                loading ||
                                                addingRecordings ||
                                                !canSelect(row) ||
                                                (
                                                    selected.size >= 500 &&
                                                    !selected.has(rowKey(row))
                                                )
                                            }
                                            onChange={() => toggleSelection(row)}
                                            slotProps={{
                                                input: {
                                                    "aria-label":
                                                        `${row.gloss}, paar ${row.pair_number} selecteren`,
                                                },
                                            }}
                                        />
                                    </TableCell>
                                )}
                                <TableCell sx={{ width: 320, minWidth: 280 }}>
                                    <Stack spacing={1.5}>
                                        {row.videos.length === 0 && "Geen video"}

                                        {row.videos.map((video) => (
                                            video.text.trim() ? (
                                                examples ? <ExampleVideo key={video.id} video={video} /> :
                                                <EtymologyPlayer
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

                                <TableCell sx={{ minWidth: 240, maxWidth: 480 }}>
                                    <Stack spacing={2}>
                                        {row.texts.length === 0 && "Geen tekst"}

                                        {row.texts.map((text) => (
                                            <Typography
                                                key={text.id}
                                                variant="body2"
                                                sx={{
                                                    whiteSpace: "pre-wrap",
                                                    overflowWrap: "anywhere",
                                                }}
                                            >
                                                {text.text || "Lege tekst"}
                                            </Typography>
                                        ))}
                                    </Stack>
                                </TableCell>

                                <TableCell sx={{ minWidth: 170 }}>
                                    <Stack spacing={0.75}>
                                        {row.detail_url ? (
                                            <Link href={row.detail_url}
                                                  fontWeight={700}>
                                                {row.gloss || "Zonder gloss"}
                                            </Link>
                                        ) : (
                                            <Typography fontWeight={700}>
                                                {row.gloss || "Zonder gloss"}
                                            </Typography>
                                        )}

                                        <Typography variant="caption">
                                            Signbank-ID: {row.signbank_id}
                                        </Typography>

                                        <Typography variant="caption">
                                            Paar: {row.pair_number ?? "Onbekend"}
                                        </Typography>

                                        {row.ambiguous && (
                                            <Alert severity="warning">
                                                Controleer de koppeling van
                                                video en tekst voor dit paar.
                                            </Alert>
                                        )}
                                    </Stack>
                                </TableCell>

                                <TableCell>
                                    <Chip label={row.status_label}
                                          size="small" variant="outlined" />
                                </TableCell>

                                <TableCell>
                                    <Chip
                                        label={row.published ? "Ja" : "Nee"}
                                        size="small"
                                        variant="outlined"
                                        color={row.published ? "success" : "default"}
                                    />
                                </TableCell>
                                <TableCell>
                                    {data.canEdit && (
                                        <Button
                                            variant="outlined"
                                            size="small"
                                            disabled={
                                                !row.edit_url ||
                                                row.ambiguous
                                            }
                                            onClick={() => openEditor(row)}
                                            sx={{ textTransform: "none" }}
                                        >
                                            Bewerken
                                        </Button>
                                    )}
                                </TableCell>
                            </TableRow>
                        ))}

                        {data.rows.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={data.canEdit ? 7 : 6}>
                                    {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                                    Geen etymologie gevonden.
                                    */}
                                    {examples ? "Geen voorbeeldzinnen gevonden." : "Geen etymologie gevonden."}
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </TableContainer>

            <Box
                ref={loadMoreRef}
                sx={{
                    minHeight: 72,
                    display: "flex",
                    justifyContent: "center",
                    alignItems: "center",
                    py: 2,
                }}
            >
                <Stack spacing={1} alignItems="center">
                    {loading && (
                        <Stack direction="row" spacing={1}
                               alignItems="center" role="status">
                            <CircularProgress size={22} />
                            <Typography variant="body2">
                                {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                                Meer etymologie laden…
                                */}
                                Meer laden…
                            </Typography>
                        </Stack>
                    )}

                    {error && (
                        <Alert
                            severity="error"
                            action={
                                <Button
                                    color="inherit"
                                    onClick={() =>
                                        setRetry((value) => value + 1)
                                    }
                                >
                                    Opnieuw
                                </Button>
                            }
                        >
                            {error}
                        </Alert>
                    )}

                    {!loading && !error && data.page < data.pageCount && (
                        <Button
                            variant="outlined"
                            onClick={() => setRequestedPage(data.page + 1)}
                        >
                            Meer laden
                        </Button>
                    )}

                    {!loading && data.page >= data.pageCount && (
                        <Typography variant="body2" color="text.secondary">
                            Alle {numberFormat.format(data.filteredCount)}
                            {" resultaten geladen"}
                        </Typography>
                    )}
                </Stack>
            </Box>
                        <Dialog
                open={Boolean(editingRow)}
                onClose={closeEditor}
                // verwijderd stukje + waarom: de sluitfunctie controleert zelf of opslaan bezig is.
                //                 disableEscapeKeyDown={editBusy}

                fullWidth
                maxWidth="md"
            >
                <DialogTitle>
                    {/* verwijderd stukje + waarom: inhoudstype bepaalt de tekst.
                    Etymologie bewerken
                    */}
                    {title} bewerken
                    {editingRow && (
                        <Typography component="span" variant="body2"
                                    sx={{ display: "block", mt: 0.5 }}>
                            {editingRow.gloss}
                            {" — paar "}{editingRow.pair_number}
                        </Typography>
                    )}
                </DialogTitle>

                <DialogContent dividers>
                    {/* verwijderd stukje + waarom: geen etymologiestatus op een voorbeeldzin.
                    {editingRow && (
                        <EtymologyStatusEditor
                    */}
                    {/* verwijderd stukje + waarom: ook het voorbeeldzinvenster toont de werkstatus.
                    {editingRow && !examples && (
                    */}
                    {editingRow && (
                        <EtymologyStatusEditor
                            key={`status:${editingRow.signbank_id}:${editingRow.pair_number}`}
                            row={editingRow}
                            csrfToken={data.csrfToken}
                            disabled={editBusy}
                            onBusyChange={setEditBusy}
                            onChanged={() => setEditChanged(true)}
                        />
                    )}
                    {/* verwijderd stukje + waarom: open de editor van het juiste type.
                    {editingRow && (
                        <EtymologyPairs
                    */}
                    {editingRow && (
                        <Editor
                            key={`${editingRow.signbank_id}:${editingRow.pair_number}`}
                            url={editingRow.edit_url}
                            pairNumber={editingRow.pair_number}
                            allowCreate={false}
                            // verwijderd stukje + waarom: in beide lijstvensters mag een bewerker het geselecteerde paar verwijderen.
                            //                             allowDelete={false}
                            allowDelete
                            onBusyChange={setEditBusy}
                            onChanged={() => setEditChanged(true)}
                            disabled={editBusy}
                        />
                    )}
                </DialogContent>

                <DialogActions>
                    <Button
                        onClick={closeEditor}
                        disabled={editBusy}
                    >
                        Sluiten
                    </Button>
                </DialogActions>
            </Dialog>
        </Stack>
    );
}