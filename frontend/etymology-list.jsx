import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, Link,
    MenuItem, Paper, Stack, Table,
    TableBody, TableCell, TableContainer, TableHead,
    TableRow, TableSortLabel, TextField, Typography,
    Dialog, DialogTitle, DialogContent, DialogActions,
} from "@mui/material";
import {
    EtymologyPlayer,
    EtymologyPairs,
} from "./etymology-pairs.jsx";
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

export function EtymologyList({ dataUrl, listUrl }) {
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
                        "Etymologie ophalen mislukt. " +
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
                        failure.message || "Etymologie ophalen mislukt."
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
                        "Etymologie ophalen mislukt. " +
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
                        failure.message || "Etymologie ophalen mislukt."
                    );
                }
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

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
                <Typography>Etymologie laden…</Typography>
            </Stack>
        );
    }

    return (
        <Stack spacing={2}>
            <Stack direction="row" useFlexGap flexWrap="wrap"
                   alignItems="center" justifyContent="space-between"
                   spacing={1}>
                <Typography component="h1" variant="h4" fontWeight={700}>
                    Etymologie
                </Typography>

                <Typography variant="body2">
                    <strong>
                        {numberFormat.format(data.filteredCount)} resultaten
                    </strong>
                    {" / "}{numberFormat.format(data.totalCount)} totaal
                </Typography>
            </Stack>

            <Paper component="form" variant="outlined"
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
                            ["unclassified", "Nog niet ingedeeld"],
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

            <TableContainer component={Paper} variant="outlined">
                <Table aria-label="Etymologieparen" sx={{ minWidth: 1000 }}>
                    <TableHead>
                        <TableRow>
                            <TableCell>Video</TableCell>
                            <TableCell>Tekst</TableCell>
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
                                <TableCell sx={{ width: 320, minWidth: 280 }}>
                                    <Stack spacing={1.5}>
                                        {row.videos.length === 0 && "Geen video"}

                                        {row.videos.map((video) => (
                                            video.text.trim() ? (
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
                                <TableCell colSpan={6}>
                                    Geen etymologie gevonden.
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
                                Meer etymologie laden…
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
                disableEscapeKeyDown={editBusy}
                fullWidth
                maxWidth="md"
            >
                <DialogTitle>
                    Etymologie bewerken
                    {editingRow && (
                        <Typography component="span" variant="body2"
                                    sx={{ display: "block", mt: 0.5 }}>
                            {editingRow.gloss}
                            {" — paar "}{editingRow.pair_number}
                        </Typography>
                    )}
                </DialogTitle>

                <DialogContent dividers>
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
                    {editingRow && (
                        <EtymologyPairs
                            key={`${editingRow.signbank_id}:${editingRow.pair_number}`}
                            url={editingRow.edit_url}
                            pairNumber={editingRow.pair_number}
                            allowCreate={false}
                            allowDelete={false}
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