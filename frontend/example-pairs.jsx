// verwijderd stukje + waarom: de gedeelde kaart beheert beide knoppen.
// import { PairDeleteButton } from "./pair-delete-button.jsx";
import { PairCard, PairVideo } from "./pair-card.jsx";
import React, { useEffect, useRef, useState } from "react";
import { Alert, Button, Checkbox, FormControlLabel, Paper, Stack, TextField, Typography } from "@mui/material";
import { RecordingCamera } from "./etymology-camera.jsx";

export function ExampleVideo({ video }) {
    const src = video?.preview || video?.text;
    if (!src || !/^(?:https?:\/\/|\/(?!\/)|blob:)/i.test(src)) return null;
    // verwijderd stukje + waarom: dezelfde speler voor lokale video’s.
    //     return <video controls playsInline preload="metadata" src={src}
    //         style={{ width: "100%", maxHeight: 300, background: "#111" }} />;
    return <PairVideo src={src} />;
}

// Eén invoercomponent voor nieuw gebaar, bewerken en de tabel met voorbeeldzinnen.
export function ExampleFields({ value, onChange, disabled, allowPlan = false }) {
    const [preview, setPreview] = useState("");
    const file = value?.file;
    useEffect(() => {
        if (!file) { setPreview(""); return; }
        const url = URL.createObjectURL(file);
        setPreview(url);
        return () => URL.revokeObjectURL(url);
    }, [file]);
    if (!value) return <Button type="button" disabled={disabled} variant="outlined"
        onClick={() => onChange({ text: "" })}>Nieuw voorbeeldzinpaar</Button>;
    const update = patch => onChange({ ...value, ...patch });
    const choose = next => {
        if (next) update({ file: next, camera: false });
    };
    return <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack spacing={1.5}>
            <TextField required multiline fullWidth size="small" label="Nederlandse vertaling"
                value={value.text} disabled={disabled} onChange={e => update({ text: e.target.value })} />
            {preview ? <ExampleVideo video={{ text: preview }} /> : <ExampleVideo video={value.pair?.videos[0]} />}
            {file?.size > 250 * 1024 * 1024 && <Alert severity="error">De video mag maximaal 250 MB zijn.</Alert>}
            {value.camera ? <RecordingCamera filePrefix="voorbeeldzin" onRecorded={choose}
                onCancel={() => update({ camera: false })} /> :
                <Stack direction="row" useFlexGap flexWrap="wrap" spacing={1}>
                    <Button disabled={disabled} onClick={() => update({ camera: true })}>Camera openen</Button>
                    <Button component="label" disabled={disabled}>Video kiezen
                        <input hidden type="file" accept="video/*" onChange={e => choose(e.target.files[0])} />
                    </Button>
                    {file && <Button disabled={disabled} onClick={() => update({ file: null })}>Keuze wissen</Button>}
                </Stack>}
            {allowPlan && <FormControlLabel label="Gepubliceerd" control={<Checkbox disabled={disabled}
                checked={Boolean(value.published)} onChange={e => update({ published: e.target.checked })} />} />}
            <Button disabled={disabled} onClick={() => onChange(null)}>Annuleren</Button>
        </Stack>
    </Paper>;
}

export function ExamplePairs({ url, pairNumber, disabled, onChanged, onBusyChange }) {
    const [data, setData] = useState(null);
    const [draft, setDraft] = useState(null);
    const [notice, setNotice] = useState(null);
    const [reload, setReload] = useState(0);
    const lock = useRef(false);
    useEffect(() => {
        const controller = new AbortController();
        fetch(url, { signal: controller.signal, cache: "no-store" }).then(async response => {
            if (!response.ok) throw new Error();
            setData(await response.json());
        }).catch(() => {
            if (!controller.signal.aborted) setNotice(["error", "Voorbeeldzinnen ophalen mislukt."]);
        });
        return () => controller.abort();
    }, [url, reload]);

    async function remove(pair) {
        if (lock.current || disabled || !window.confirm(
            `Voorbeeldzinpaar ${pair.pairNumber} verwijderen? De vertaling en videoverwijzing verdwijnen uit Signbank. De eigen video wordt gearchiveerd.`
        )) return;
        lock.current = true;
        onBusyChange(true);
        setNotice(null);
        try {
            const response = await fetch(data.deleteUrl, {
                method: "POST", headers: { "X-CSRFToken": data.csrfToken },
                body: new URLSearchParams({ pair_number: pair.pairNumber, expected_revision: pair.revision }),
            });
            const result = await response.json();
            if (!response.ok || !result.success) {
                setNotice(["error", result.error || "Verwijdering niet bevestigd."]);
                return;
            }
            setData(old => ({ ...old, pairs: old.pairs.filter(p => p.pairNumber !== pair.pairNumber) }));
            setNotice([result.warning ? "warning" : "success", result.warning || "Voorbeeldzinpaar verwijderd."]);
            onChanged();
        } catch {
            setNotice(["error", "Geen bevestiging ontvangen. Controleer het paar voordat je opnieuw probeert."]);
        } finally {
            lock.current = false;
            onBusyChange(false);
        }
    }

    async function submit(plan) {
        if (lock.current || !draft) return;
        lock.current = true;
        onBusyChange(true);
        setNotice(null);
        const body = new FormData();
        body.set("signbank_id", data.signbankId);
        body.set("action", "plan");
        body.set("text", draft.text);
        body.set("published", draft.published ? "1" : "0");
        body.set("source_type", draft.file ? "upload" : "keep");
        if (draft.file) body.set("video", draft.file);
        if (draft.pair) {
            body.set("pair_number", draft.pair.pairNumber);
            body.set(plan ? "revision" : "expected_revision", draft.pair.revision);
        }
        try {
            const response = await fetch(plan ? data.planUrl : data.saveUrl,
                { method: "POST", headers: { "X-CSRFToken": data.csrfToken }, body });
            const result = await response.json();
            if (!response.ok) {
                setNotice(["error", result.error || "Opslaan mislukt."]);
                return;
            }
            setNotice([result.warning ? "warning" : "success", result.warning ||
                (plan ? "Toegevoegd aan opnames." : "Voorbeeldzinpaar opgeslagen.")]);
            setDraft(null);
            setReload(x => x + 1);
            onChanged();
        } catch {
            setNotice(["error", "Geen bevestiging. Controleer eerst of het paar al is opgeslagen."]);
        } finally {
            lock.current = false;
            onBusyChange(false);
        }
    }

    return <Stack spacing={1.5} className="example-pairs">
        {notice && <Alert severity={notice[0]}>{notice[1]}</Alert>}
        {!data && !notice && <Typography>Laden…</Typography>}
        {!draft && data?.pairs.filter(p => pairNumber == null || p.pairNumber === pairNumber).map(p =>
            <PairCard key={p.revision} pair={p} label="Voorbeeldzinpaar" canEdit={data.canEdit}
                disabled={disabled} onRemove={() => remove(p)}
                onEdit={() => setDraft({ pair: p, text: p.texts[0]?.text || "", published: p.published })}
                renderVideo={video => <ExampleVideo video={video} />} />)}
        {data?.canEdit && (draft || pairNumber == null) &&
            <ExampleFields value={draft} onChange={setDraft} disabled={disabled} allowPlan />}
        {draft && !draft.camera && <Stack spacing={1} direction="row">
            <Button variant="contained" disabled={disabled || !draft.text.trim() ||
                (!draft.file && !draft.pair?.videos.length) || draft.file?.size > 250 * 1024 * 1024}
                onClick={() => submit(false)}>Paar opslaan</Button>
            {!draft.file && <Button disabled={disabled || !draft.text.trim()}
                onClick={() => submit(true)}>Toevoegen aan opnames</Button>}
        </Stack>}
    </Stack>;
}

// verwijderd stukje + waarom: beide editors delen nu de videokaart van Voorbeeldzin.
//         {!draft && data?.pairs.filter(p => pairNumber == null || p.pairNumber === pairNumber).map(p =>
//             <Paper key={p.revision} variant="outlined" sx={{ p: 1.5 }}>
//                 <Typography variant="subtitle2">Paar {p.pairNumber} · {p.published ? "Gepubliceerd" : "Intern"}</Typography>
//                 {p.videos.map(v => <ExampleVideo key={v.id} video={v} />)}
//                 {p.texts.map(t => <Typography key={t.id}>{t.text}</Typography>)}
//                 {p.ambiguous ? <Alert severity="warning">Controleer de dubbele koppeling in Signbank.</Alert> :
//                     data.canEdit && <Button disabled={disabled} onClick={() => setDraft({
//                         pair: p, text: p.texts[0]?.text || "", published: p.published
//                     })}>Voorbeeldzinpaar bewerken</Button>}
//                 {/* verwijderd stukje + waarom: dezelfde rode tekstknop voor etymologie en voorbeeldzin.
//                 {data.canEdit && !p.ambiguous && <Button color="error" disabled={disabled}
//                     onClick={() => remove(p)}>Paar verwijderen</Button>}
//                 */}
//                 {data.canEdit && !p.ambiguous &&
//                     <PairDeleteButton disabled={disabled} onClick={() => remove(p)} />}
//             </Paper>)}
