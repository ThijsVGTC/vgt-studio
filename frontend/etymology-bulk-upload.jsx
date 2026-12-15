import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Box, Button, Chip, CircularProgress, LinearProgress,
    Paper, Stack, Table, TableBody, TableCell, TableContainer,
    TableHead, TableRow, Typography,
} from "@mui/material";

const statusLabels = {
    waiting: "Wachtend",
    uploading: "Uploaden",
    processing: "Video verwerken",
    success: "Gekoppeld",
    invalid: "Ongeldig bestand",
    error: "Niet gekoppeld",
    unknown: "Controle nodig",
};

const statusColors = {
    waiting: "default",
    uploading: "info",
    processing: "info",
    success: "success",
    invalid: "error",
    error: "error",
    unknown: "warning",
};

function uploadVideo(url, csrfToken, file, onProgress) {
    return new Promise((resolve) => {
        const request = new XMLHttpRequest();
        let finished = false;

        function finish(result) {
            if (finished) return;
            finished = true;
            resolve(result);
        }

        function uncertain() {
            finish({
                success: false,
                outcomeUnknown: true,
                error: (
                    "Geen opslagbevestiging ontvangen. " +
                    "Controleer de opnamelijst voordat je dit " +
                    "bestand opnieuw uploadt."
                ),
            });
        }

        request.upload.onprogress = (event) => {
            if (event.lengthComputable) {
                onProgress({
                    status: "uploading",
                    progress: Math.round(
                        event.loaded / event.total * 100
                    ),
                });
            }
        };

        request.upload.onload = () => {
            onProgress({
                status: "processing",
                progress: 100,
            });
        };

        request.onload = () => {
            try {
                const result = JSON.parse(request.responseText);

                if (
                    request.status >= 200 &&
                    request.status < 300 &&
                    result.success === true
                ) {
                    finish(result);
                    return;
                }

                finish({
                    success: false,
                    outcomeUnknown:
                        result.outcomeUnknown !== false,
                    error: result.error || "Upload niet bevestigd.",
                });
            } catch {
                uncertain();
            }
        };

        request.onerror = uncertain;
        request.ontimeout = uncertain;
        request.onabort = uncertain;

        try {
            request.open("POST", url);
            request.withCredentials = true;
            request.setRequestHeader("Accept", "application/json");
            request.setRequestHeader("X-CSRFToken", csrfToken);

            const body = new FormData();
            body.set("video", file);
            request.send(body);
        } catch {
            uncertain();
        }
    });
}

export function EtymologyBulkUpload({ dataUrl }) {
    const [config, setConfig] = useState(null);
    const [configError, setConfigError] = useState("");
    const [retry, setRetry] = useState(0);
    const [rows, setRows] = useState([]);
    const [running, setRunning] = useState(false);
    const [stopRequested, setStopRequested] = useState(false);
    const [notice, setNotice] = useState(null);

    const runningRef = useRef(false);
    const stopRef = useRef(false);
    const mountedRef = useRef(true);

    useEffect(() => {
        mountedRef.current = true;

        return () => {
            mountedRef.current = false;
            stopRef.current = true;
        };
    }, []);

    useEffect(() => {
        const controller = new AbortController();
        setConfigError("");

        async function load() {
            try {
                const response = await fetch(dataUrl, {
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
                        "Uploadpagina laden mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!result.urls?.submit) {
                    throw new Error(
                        "Onvolledige uploadgegevens ontvangen."
                    );
                }

                if (!controller.signal.aborted) {
                    setConfig(result);
                }
            } catch (failure) {
                if (!controller.signal.aborted) {
                    setConfigError(failure.message);
                }
            }
        }

        load();
        return () => controller.abort();
    }, [dataUrl, retry]);

    useEffect(() => {
        if (!running) return;

        function beforeUnload(event) {
            event.preventDefault();
            event.returnValue = "";
        }

        window.addEventListener("beforeunload", beforeUnload);

        return () => {
            window.removeEventListener(
                "beforeunload",
                beforeUnload
            );
        };
    }, [running]);

    function updateRow(id, updates) {
        if (!mountedRef.current) return;

        setRows((current) => current.map((row) =>
            row.id === id ? { ...row, ...updates } : row
        ));
    }

    function chooseFiles(event) {
        const files = Array.from(event.target.files || []);
        event.target.value = "";

        if (!files.length || runningRef.current) return;

        const names = new Set();

        const selected = files.map((file, index) => {
            // verwijderd stukje + waarom: ook voorbeeldzinparen en nieuwe opdrachten herkennen.
            //             const match = /^(.+)-ety-([0-9]+)\.mp4$/i.exec(
            const match = /^(.+)-(?:ety-|vbz-(?:nieuw)?)([0-9]+)\.mp4$/i.exec(
                file.name.trim()
            );
            const nameKey = file.name.trim().toLowerCase();
            let message = "";

            // verwijderd stukje + waarom: aanvaard ook GLOSS, GLOSS-ID en ID.
            //             if (
            //                 !match ||
            //                 !match[1].trim() ||
            //                 match[1].trim().length > 255 ||
            //                 match[2].length > 10 ||
            //                 Number(match[2]) > 2147483647
            //             ) {
            //                 message = (
            //                     // verwijderd stukje + waarom: instructie voor beide soorten.
            //                     //                     "Gebruik GLOSS-ety-PAARNUMMER.mp4, " +
            //                     //                     "bijvoorbeeld AA-GENT-A-ety-2.mp4."
            //                     "Gebruik de naam van het opnamescherm met -ety- of -vbz-."
            //                 );
            // De server verifieert de gloss en het Signbank-ID voor gewone gebaren.
            const valid = match
                ? match[1].trim() && match[2].length <= 10 && Number(match[2]) <= 2147483647
                : /^.+\.mp4$/i.test(nameKey) && !/-(ety|vbz)-/i.test(nameKey) && nameKey.slice(0, -4).trim();
            if (!valid) {
                message = "Controleer de bestandsnaam en gebruik een MP4-bestand.";
            } else if (
                !file.size ||
                file.size > config.maxUploadBytes
            ) {
                message = (
                    "Kies een niet-lege video van maximaal 250 MB."
                );
            } else if (names.has(nameKey)) {
                message = (
                    "Deze bestandsnaam staat al in deze batch."
                );
            }

            names.add(nameKey);

            return {
                id: `${Date.now()}-${index}`,
                file,
                name: file.name,
                size: file.size,
                status: message ? "invalid" : "waiting",
                progress: 0,
                message,
            };
        });

        setRows(selected);
        setNotice(null);
        setStopRequested(false);
    }

    async function startUpload() {
        if (
            runningRef.current ||
            !config?.canUpload
        ) {
            return;
        }

        const pending = rows.filter(
            (row) => row.status === "waiting"
        );

        if (!pending.length) return;

        runningRef.current = true;
        stopRef.current = false;
        setRunning(true);
        setStopRequested(false);
        setNotice(null);

        let reason = "done";

        try {
            for (const row of pending) {
                if (stopRef.current) {
                    reason = "stopped";
                    break;
                }

                updateRow(row.id, {
                    status: "uploading",
                    progress: 0,
                    message: "",
                });

                const result = await uploadVideo(
                    config.urls.submit,
                    config.csrfToken,
                    row.file,
                    (progress) => updateRow(row.id, progress)
                );

                if (!mountedRef.current) return;

                if (result.success) {
                    updateRow(row.id, {
                        status: "success",
                        progress: 100,
                        message: result.message,
                    });
                } else {
                    const uncertain = (
                        result.outcomeUnknown !== false
                    );

                    updateRow(row.id, {
                        status: uncertain ? "unknown" : "error",
                        message: result.error,
                    });

                    if (uncertain) {
                        reason = "unknown";
                        break;
                    }
                }
            }

            if (mountedRef.current) {
                setNotice({
                    severity: reason === "unknown"
                        ? "warning"
                        : "info",
                    text: reason === "unknown"
                        ? (
                            "De batch is gestopt omdat een " +
                            "opslagbevestiging ontbreekt. " +
                            "Controleer de opnamelijst. Dit bestand " +
                            "wordt niet automatisch opnieuw verstuurd."
                        )
                        : reason === "stopped"
                            ? (
                                "De batch is onderbroken. " +
                                "De resterende bestanden blijven wachten."
                            )
                            : (
                                "De batch is verwerkt. " +
                                "Bekijk het resultaat per bestand."
                            ),
                });
            }
        } finally {
            runningRef.current = false;

            if (mountedRef.current) {
                setRunning(false);
                setStopRequested(false);
            }
        }
    }

    function requestStop() {
        stopRef.current = true;
        setStopRequested(true);
    }

    if (!config) {
        return configError ? (
            <Alert
                severity="error"
                action={
                    <Button color="inherit"
                        onClick={() => setRetry((value) => value + 1)}>
                        Opnieuw
                    </Button>
                }
            >
                {configError}
            </Alert>
        ) : (
            <Stack direction="row" spacing={2} alignItems="center"
                   role="status">
                <CircularProgress size={24} />
                <Typography>Uploadpagina laden…</Typography>
            </Stack>
        );
    }

    const successCount = rows.filter(
        (row) => row.status === "success"
    ).length;

    const errorCount = rows.filter(
        (row) => ["invalid", "error"].includes(row.status)
    ).length;

    const unknownCount = rows.filter(
        (row) => row.status === "unknown"
    ).length;

    const waitingCount = rows.filter(
        (row) => row.status === "waiting"
    ).length;

    const handledCount = (
        successCount + errorCount + unknownCount
    );

    const percentage = rows.length
        ? Math.round(handledCount / rows.length * 100)
        : 0;

    return (
        <Stack spacing={2}>
            <Stack direction="row" spacing={1}
                   useFlexGap flexWrap="wrap"
                   alignItems="center"
                   justifyContent="space-between">
                <Typography component="h1" variant="h4"
                            fontWeight={700}>
                    {/* verwijderd stukje + waarom: dezelfde batch mag beide typen bevatten.
                    Bulk-upload etymologie
                    */}
                    Bulk-upload
                </Typography>

                {/* verwijderd stukje + waarom: terug naar de juiste opnamelijst.
                <Button
                    href={config.urls.recordingList}
                    disabled={running}>
                    Etymologieopnames
                </Button>
                */}
                {/* verwijderd stukje + waarom: één link opent de drie opnametabs.
                <Stack direction="row" useFlexGap flexWrap="wrap">
                    <Button disabled={running} href={config.urls.recordingList}>Opnames etymologie</Button>
                    <Button disabled={running} href={config.urls.examples}>Opnames voorbeeldzin</Button>
                </Stack>
                */}
                <Button disabled={running} href={config.urls.recordings} variant="outlined">Opnames</Button>
            </Stack>

            <Alert severity="info">
                {/* verwijderd stukje + waarom: onderscheid tussen bestaand paar en nieuwe opdracht.
                Gebruik bestandsnamen zoals AA-GENT-A-ety-2.mp4.
                */}
                {/* verwijderd stukje + waarom: toon de namen voor alle drie de soorten.
                Selecteer etymologie en voorbeeldzinnen samen. Kopieer de naam uit het opnamescherm,
                bijvoorbeeld AA-GENT-A-ety-2.mp4, AA-GENT-A-vbz-2.mp4 of AA-GENT-A-vbz-nieuw17.mp4.
                */}
                Combineer de drie soorten in één selectie. Gebruik voor een gebaar MAROKKO-D.mp4,
                MAROKKO-D-7270.mp4 of 7270.mp4. Gebruik voor etymologie AA-GENT-A-ety-2.mp4
                en voor een voorbeeldzin AA-GENT-A-vbz-2.mp4 of AA-GENT-A-vbz-nieuw17.mp4.
                De opname moet bij ‘Opname gemaakt / wacht op upload’
                staan. De video gaat daarna naar videocontrole.
            </Alert>

            {!config.canUpload && (
                <Alert severity="warning">
                    Je hebt geen toestemming om video’s te uploaden.
                </Alert>
            )}

            <Paper variant="outlined" sx={{ p: 2 }}>
                <Stack spacing={2}>
                    <Stack direction="row" spacing={1}
                           useFlexGap flexWrap="wrap">
                        <Button
                            component="label"
                            variant="outlined"
                            disabled={running || !config.canUpload}>
                            Videobestanden kiezen

                            <input
                                type="file"
                                accept=".mp4,video/mp4"
                                multiple
                                hidden
                                disabled={running || !config.canUpload}
                                onChange={chooseFiles}
                            />
                        </Button>

                        <Button
                            variant="contained"
                            disableElevation
                            disabled={
                                running ||
                                !config.canUpload ||
                                waitingCount === 0
                            }
                            onClick={startUpload}>
                            {handledCount > 0
                                ? `Upload wachtende bestanden (${waitingCount})`
                                : `Start upload (${waitingCount})`}
                        </Button>

                        {running && (
                            <Button
                                variant="outlined"
                                disabled={stopRequested}
                                onClick={requestStop}>
                                {stopRequested
                                    ? "Stopt na dit bestand…"
                                    : "Stop na huidig bestand"}
                            </Button>
                        )}

                        <Button
                            disabled={running || rows.length === 0}
                            onClick={() => {
                                setRows([]);
                                setNotice(null);
                            }}>
                            Lijst wissen
                        </Button>
                    </Stack>

                    <Typography variant="body2"
                                color="text.secondary">
                        Maximaal 250 MB per bestand.
                        Bestanden worden één voor één verwerkt.
                    </Typography>
                </Stack>
            </Paper>

            {rows.length > 0 && (
                <Paper variant="outlined" sx={{ p: 2 }}>
                    <Stack spacing={2}>
                        <Stack direction="row" spacing={2}
                               useFlexGap flexWrap="wrap">
                            {[
                                ["Totaal", rows.length],
                                ["Gekoppeld", successCount],
                                ["Niet gekoppeld", errorCount],
                                ["Controle nodig", unknownCount],
                                ["Wachtend", waitingCount],
                            ].map(([label, value]) => (
                                <Box key={label} sx={{ minWidth: 100 }}>
                                    <Typography variant="h5"
                                                fontWeight={700}>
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
                            value={percentage}
                            aria-label="Voortgang bulk-upload"
                        />

                        <Typography variant="body2" role="status">
                            {handledCount} van {rows.length} afgehandeld
                            {" · "}{percentage}%
                        </Typography>
                    </Stack>
                </Paper>
            )}

            {notice && (
                <Alert severity={notice.severity}>
                    {notice.text}
                </Alert>
            )}

            {rows.length > 0 && (
                <TableContainer component={Paper} variant="outlined">
                    {/* verwijderd stukje + waarom: gedeelde resultaten.
                    <Table aria-label="Resultaten etymologie bulk-upload"
                    */}
                    <Table aria-label="Resultaten bulk-upload"
                           sx={{ minWidth: 850 }}>
                        <TableHead>
                            <TableRow>
                                <TableCell>Type</TableCell>
                                <TableCell>Bestand</TableCell>
                                <TableCell>Grootte</TableCell>
                                <TableCell>Status</TableCell>
                                <TableCell>Upload</TableCell>
                                <TableCell>Resultaat</TableCell>
                            </TableRow>
                        </TableHead>

                        <TableBody>
                            {rows.map((row) => (
                                <TableRow key={row.id}
                                    sx={{
                                        "& > td": {
                                            verticalAlign: "top",
                                        },
                                    }}>
                                    {/* verwijderd stukje + waarom: herken gebaren in de resultaten.
                                    <TableCell>{/-vbz-(nieuw)?[0-9]+\.mp4$/i.test(row.name.trim())
                                        ? "Voorbeeldzin" : /-ety-[0-9]+\.mp4$/i.test(row.name.trim()) ? "Etymologie" : "—"}</TableCell>
                                    */}
                                    <TableCell>{/-vbz-(nieuw)?[0-9]+\.mp4$/i.test(row.name.trim())
                                        ? "Voorbeeldzin" : /-ety-[0-9]+\.mp4$/i.test(row.name.trim()) ? "Etymologie" : /\.mp4$/i.test(row.name.trim()) ? "Gebaar" : "—"}</TableCell>
                                    <TableCell sx={{
                                        maxWidth: 320,
                                        overflowWrap: "anywhere",
                                    }}>
                                        {row.name}
                                    </TableCell>

                                    <TableCell sx={{
                                        whiteSpace: "nowrap",
                                    }}>
                                        {(row.size / 1024 / 1024).toFixed(1)}
                                        {" MB"}
                                    </TableCell>

                                    <TableCell>
                                        <Chip
                                            size="small"
                                            variant="outlined"
                                            label={statusLabels[row.status]}
                                            color={statusColors[row.status]}
                                        />
                                    </TableCell>

                                    <TableCell sx={{ minWidth: 150 }}>
                                        {row.status === "uploading" && (
                                            <Stack spacing={0.5}>
                                                <LinearProgress
                                                    variant="determinate"
                                                    value={row.progress}
                                                />
                                                <Typography variant="caption">
                                                    {row.progress}%
                                                </Typography>
                                            </Stack>
                                        )}

                                        {row.status === "processing" && (
                                            <Stack spacing={0.5}>
                                                <LinearProgress />
                                                <Typography variant="caption">
                                                    Upload klaar,
                                                    video verwerken…
                                                </Typography>
                                            </Stack>
                                        )}

                                        {row.status === "success" && "100%"}
                                    </TableCell>

                                    <TableCell sx={{
                                        minWidth: 240,
                                        maxWidth: 450,
                                        overflowWrap: "anywhere",
                                    }}>
                                        {row.message || "—"}
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </TableContainer>
            )}
        </Stack>
    );
}