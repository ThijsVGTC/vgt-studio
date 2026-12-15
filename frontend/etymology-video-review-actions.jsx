import { StudioStack as Stack } from "./recording-layout.jsx";
import React, { useRef, useState } from "react";
import { Checkbox, FormControlLabel } from "@mui/material";
import {
    // verwijderd stukje + waarom: gedeelde MUI 9-uitlijning.
    //     Alert, Button, CircularProgress, Stack, TextField,
    Alert, Button, CircularProgress,  TextField,
} from "@mui/material";

export function EtymologyVideoReviewActions({
    row, csrfToken, busy, onBusyChange, onReviewed, onRefresh,
}) {
    const [published, setPublished] = useState(Boolean(row.published));
    const [remarks, setRemarks] = useState("");
    const [action, setAction] = useState("");
    const [error, setError] = useState("");
    const [blocked, setBlocked] = useState(false);
    const [needsRemarks, setNeedsRemarks] = useState(false);
    const lock = useRef(false);
    const remarksInput = useRef(null);
    const working = busy || Boolean(action);

    async function submitReview(kind) {
        if (lock.current || working || blocked) return;

        const rejecting = kind === "reject";

        if (rejecting ? !row.canReject : !row.canApprove) return;

        if (rejecting && !remarks.trim()) {
            setNeedsRemarks(true);
            remarksInput.current?.focus();
            return;
        }

        const url = rejecting ? row.rejectUrl : row.approveUrl;

        if (!url || !csrfToken || !row.updatedAt) {
            setError(
                "De beoordelingsgegevens ontbreken. Vernieuw de lijst."
            );
            setBlocked(true);
            return;
        }

        lock.current = true;
        onBusyChange(true);
        setAction(kind);
        setError("");
        setNeedsRemarks(false);

        let confirmed = false;

        try {
            const body = new FormData();
            body.set("remarks", remarks.trim());
            if (row.version != null) {
                body.set("id", row.recordingId);
                body.set("action", rejecting ? "reject" : "approve");
                body.set("version", row.version);
                body.set("published", published ? "1" : "0");
            }
            body.set("expected_updated_at", row.updatedAt);

            const response = await fetch(url, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body,
            });

            if (
                response.redirected ||
                !response.headers.get("content-type")
                    ?.includes("application/json")
            ) {
                throw new Error("Geen bevestiging ontvangen.");
            }

            const result = await response.json();

            if (!result || typeof result.ok !== "boolean") {
                throw new Error("Onvolledige bevestiging ontvangen.");
            }

            if (!response.ok || !result.ok) {
                setError(
                    result.error || "De beoordeling is niet gelukt."
                );
                setBlocked(
                    Boolean(result.outcomeUnknown) ||
                    response.status === 409 ||
                    response.status >= 500
                );
                return;
            }

            confirmed = true;
            await onReviewed(result);
        } catch {
            setBlocked(true);
            setError(
                confirmed
                    ? "De beoordeling is opgeslagen. Vernieuw de lijst om verder te gaan."
                    : "De uitkomst is niet bevestigd. Vernieuw de lijst voordat je opnieuw beoordeelt."
            );
        } finally {
            lock.current = false;
            setAction("");
            onBusyChange(false);
        }
    }

    return (
        <Stack spacing={2}>
            {row.version != null && <FormControlLabel label="Publiceren in Signbank"
                control={<Checkbox checked={published} disabled={working || blocked}
                    onChange={event => setPublished(event.target.checked)} />} />}
            <TextField
                label="Controleopmerking"
                multiline
                minRows={3}
                fullWidth
                value={remarks}
                inputRef={remarksInput}
                disabled={working || blocked}
                // verwijderd stukje + waarom: MUI 9 gebruikt slotProps.
                //                 inputProps={{ maxLength: 5000 }}
                slotProps={{ htmlInput: { maxLength: 5000 } }}
                error={needsRemarks && !remarks.trim()}
                helperText={
                    needsRemarks && !remarks.trim()
                        ? "Vul een opmerking in voordat je afkeurt."
                        : "Verplicht bij afkeuren; optioneel bij goedkeuren."
                }
                onChange={(event) => setRemarks(event.target.value)}
            />

            {error && (
                <Alert severity="error" role="alert">
                    {error}
                </Alert>
            )}

            <Stack
                direction="row"
                spacing={1}
                useFlexGap
                flexWrap="wrap"
            >
                <Button
                    variant="contained"
                    color="success"
                    disabled={working || blocked || !row.canApprove}
                    onClick={() => submitReview("approve")}
                    startIcon={
                        action === "approve"
                            ? <CircularProgress size={18} color="inherit" />
                            : undefined
                    }
                >
                    {action === "approve" ? "Goedkeuren…" : "Goedkeuren"}
                </Button>

                <Button
                    variant="outlined"
                    color="error"
                    disabled={working || blocked || !row.canReject}
                    onClick={() => submitReview("reject")}
                    startIcon={
                        action === "reject"
                            ? <CircularProgress size={18} color="inherit" />
                            : undefined
                    }
                >
                    {action === "reject" ? "Afkeuren…" : "Afkeuren"}
                </Button>

                {error && (
                    <Button disabled={working} onClick={onRefresh}>
                        Lijst vernieuwen
                    </Button>
                )}
            </Stack>
        </Stack>
    );
}