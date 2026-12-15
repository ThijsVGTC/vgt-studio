import React, { useState, useRef } from "react";
import { Alert, Button, Stack } from "@mui/material";
import { ExampleFields } from "./example-pairs.jsx";

// Rechtstreeks opnemen blijft mogelijk naast het gedeelde reeksscherm.
export function DirectUpload({ data }) {
    const item = data.recording;
    const [draft, setDraft] = useState(null);
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);
    const lock = useRef(false);

    async function submit() {
        if (lock.current) return;
        lock.current = true;
        setBusy(true);
        setError("");
        const body = new FormData();
        body.set("action", "submit");
        body.set("id", item.id);
        body.set("version", item.version);
        body.set("source_type", "upload");
        body.set("text", draft.text);
        body.set("video", draft.file);
        try {
            const response = await fetch(data.urls.submit, {
                method: "POST", headers: { "X-CSRFToken": data.csrfToken }, body
            });
            const result = await response.json();
            if (!response.ok || !result.ok) throw new Error(result.error || "Indienen mislukt.");
            window.location.assign(data.urls.list + "?tab=REVIEW");
        } catch (failure) {
            setError(failure.message);
            setBusy(false);
            lock.current = false;
        }
    }

    return <Stack spacing={1}>
        {error && <Alert severity="error">{error}</Alert>}
        {!draft ? <Button variant="contained" onClick={() => setDraft({ text: item.text })}>
            Camera openen of video uploaden
        </Button> : <>
            <ExampleFields value={draft} onChange={setDraft} disabled={busy} />
            <Button variant="contained" disabled={busy || draft.camera || !draft.text.trim() ||
                !draft.file || draft.file.size > 250 * 1024 * 1024} onClick={submit}>Indienen voor videocontrole</Button>
        </>}
    </Stack>;
}

// verwijderd stukje + waarom: de losse kaarten, dialoog en tabbladen zijn vervangen
// door de gedeelde opnamelijst, het opnamescherm en de videobeoordeling van etymologie.
// import React, { useEffect, useRef, useState } from "react";
// import { Alert, Box, Button, Checkbox, Dialog, DialogContent, DialogTitle,
//     FormControlLabel, Pagination, Paper, Stack, Tab, Tabs, TextField, Typography } from "@mui/material";
// // verwijderd stukje + waarom: de camera heeft nu een gedeelde export.
// // import { EtymologyCamera as RecordingCamera } from "./etymology-camera.jsx";
// import { ExampleVideo } from "./example-pairs.jsx";
// import { RecordingCamera } from "./etymology-camera.jsx";
//
// // Nieuwe inhoudstypes kunnen dezelfde lijst, camera en controledialoog gebruiken.
// const examples = { title: "Voorbeeldzinnen", field: "Nederlandse vertaling", add: "Nieuwe voorbeeldzin" };
// // verwijderd stukje + waarom: navigeren tussen inhoudstypes gebeurt bovenaan.
// // const sections = { list: "Signbank", record: "Opnames", review: "Videocontrole", done: "Goedgekeurd" };
// const sections = { review: "Te controleren", done: "Goedgekeurd" };
//
// async function json(url, options) {
//     const response = await fetch(url, options);
//     if (!response.headers.get("content-type")?.includes("application/json"))
//         throw new Error("Geen geldig antwoord. Controleer je sessie en vernieuw de lijst.");
//     const result = await response.json();
//     if (!response.ok) throw new Error(result.error || "Actie mislukt.");
//     return result;
// }
//
// function Video({ src }) {
//     return <video controls playsInline preload="metadata" src={src}
//         style={{ width: "100%", maxHeight: "40vh", background: "#111" }} />;
// }
//
// function PairDialog({ item, routes, config, edit, csrf, close, finish }) {
//     const [mode, setMode] = useState(item.state ? (item.state === "review" ? "approve" : "submit") : "details");
//     const [pairs, setPairs] = useState(null);
//     const [pair, setPair] = useState(null);
//     const [text, setText] = useState(item.text || "");
//     const [file, setFile] = useState(null);
//     const [camera, setCamera] = useState(false);
//     const [preview, setPreview] = useState("");
//     const [source, setSource] = useState("upload");
//     // verwijderd stukje + waarom: bestaande publicatiestatus vooraf invullen en bewerkbaar houden.
//     //     const [published, setPublished] = useState(false);
//     const [published, setPublished] = useState(Boolean(item.published));
//     const [note, setNote] = useState("");
//     const [busy, setBusy] = useState(false);
//     const [error, setError] = useState("");
//     const lock = useRef(false);
//
//     useEffect(() => {
//         if (item.state) return;
//         const controller = new AbortController();
//         json(routes.detail.replace(/0\/$/, item.signbank_id + "/"), { signal: controller.signal })
//             .then(data => setPairs(data.pairs))
//             .catch(e => { if (!controller.signal.aborted) setError(e.message); });
//         return () => controller.abort();
//     }, [item, routes]);
//     useEffect(() => {
//         if (!file) return;
//         const url = URL.createObjectURL(file);
//         setPreview(url);
//         return () => URL.revokeObjectURL(url);
//     }, [file]);
//
//     function plan(existing) {
//         setPair(existing);
//         setText(existing?.texts[0]?.text || "");
//         setMode("plan");
//     }
//     function choose(video, type) {
//         setCamera(false);
//         if (!video) return;
//         if (video.size > 250 * 1024 * 1024) return setError("Maximaal 250 MB per opname.");
//         setError("");
//         setSource(type);
//         setFile(video);
//     }
//     async function send(action) {
//         if (lock.current) return;
//         lock.current = true;
//         setBusy(true);
//         setError("");
//         const body = new FormData();
//         const fields = { action, signbank_id: item.signbank_id, text, source_type: source,
//             id: item.id, version: item.version, remarks: note, published: published ? 1 : 0,
//             pair_number: pair?.pairNumber, revision: pair?.revision };
//         Object.entries(fields).forEach(([key, value]) => { if (value != null) body.set(key, value); });
//         if (file) body.set("video", file);
//         try {
//             const result = await json(routes.action, { method: "POST", headers: { "X-CSRFToken": csrf }, body });
//             finish(action, result.warning);
//         } catch (e) {
//             setError(e.message);
//             setBusy(false);
//             lock.current = false;
//         }
//     }
//
//     return <Dialog open fullWidth maxWidth="sm" onClose={busy ? undefined : close} aria-labelledby="paired-title">
//         <DialogTitle id="paired-title">{item.gloss} · #{item.signbank_id}</DialogTitle>
//         <DialogContent>
//             <Stack spacing={2} sx={{ pt: 1 }}>
//                 {error && <Alert severity="error">{error}</Alert>}
//                 {mode === "details" && <>
//                     {!pairs && !error && <Typography>Laden…</Typography>}
//                     {pairs?.length === 0 && <Typography>Nog geen voorbeeldzinnen.</Typography>}
//                     {pairs?.map(p => <Paper variant="outlined" key={p.revision} sx={{ p: 2 }}>
//                         <Typography variant="subtitle2">Paar {p.pairNumber} · {p.ambiguous ? "Dubbele gegevens" :
//                             !p.complete ? "Onvolledig" : p.published ? "Gepubliceerd" : "Intern"}</Typography>
//                         {p.texts.map(t => <Typography key={t.id}>{t.text}</Typography>)}
//                         {/* verwijderd stukje + waarom: lokale testvideo gebruiken indien beschikbaar.
//                         {p.videos.filter(v => /^https?:\/\//i.test(v.text)).map(v => <Video key={v.id} src={v.text} />)}
//                         */}
//                         {p.videos.map(v => <ExampleVideo key={v.id} video={v} />)}
//                         {edit && !p.ambiguous && <Button onClick={() => plan(p)}>Opnieuw opnemen</Button>}
//                     </Paper>)}
//                     {edit && pairs && <Button variant="contained" onClick={() => plan(null)}>{config.add}</Button>}
//                 </>}
//                 {item.remarks && <Alert severity="warning">Vorige afkeuring · {item.remarks}</Alert>}
//                 {(mode === "plan" || mode === "submit") && <TextField id="paired-text" required multiline
//                     label={config.field} value={text} disabled={busy} onChange={e => setText(e.target.value)} />}
//                 {mode === "plan" && <Button disabled={busy || !text.trim()} variant="contained"
//                     onClick={() => send("plan")}>Toevoegen aan opnames</Button>}
//                 {mode === "submit" && <>
//                     {/* verwijderd stukje + waarom: eigen bestandsnaam voor voorbeeldzinnen.
//                     {camera ? <RecordingCamera onRecorded={v => choose(v, "webcam")} onCancel={() => setCamera(false)} /> :
//                     */}
//                     {camera ? <RecordingCamera filePrefix="example-sentence" onRecorded={v => choose(v, "webcam")} onCancel={() => setCamera(false)} /> :
//                         <>
//                             {(preview || item.video) && <Video src={preview || item.video} />}
//                             <Button disabled={busy} variant="outlined" onClick={() => setCamera(true)}>Camera openen</Button>
//                             <Button disabled={busy} component="label">Video kiezen (max. 250 MB)
//                                 <input id="paired-file" hidden type="file" accept="video/*"
//                                     onChange={e => choose(e.target.files[0], "upload")} /></Button>
//                             <Button disabled={busy || !file || !text.trim()} variant="contained"
//                                 onClick={() => send("submit")}>Indienen voor videocontrole</Button>
//                         </>}
//                 </>}
//                 {mode === "approve" && <>
//                     <Typography>{item.text}</Typography>
//                     <Video src={item.video} />
//                     {item.pair_number != null && <Alert severity="warning">Goedkeuren vervangt paar {item.pair_number} en past de publicatiestatus aan.</Alert>}
//                     <FormControlLabel control={<Checkbox checked={published} disabled={busy}
//                         onChange={e => setPublished(e.target.checked)} />} label="Ook publiceren in Signbank" />
//                     <Button disabled={busy} variant="contained" onClick={() => send("approve")}>Goedkeuren en opslaan</Button>
//                     <TextField id="paired-remarks" multiline label="Reden voor afkeuring" value={note}
//                         disabled={busy} onChange={e => setNote(e.target.value)} />
//                     <Button color="error" disabled={busy || !note.trim()} onClick={() => send("reject")}>Afkeuren</Button>
//                 </>}
//                 <Button disabled={busy} onClick={close}>{busy ? "Verwerken…" : "Sluiten"}</Button>
//             </Stack>
//         </DialogContent>
//     </Dialog>;
// }
//
// export function PairedWorkspace({ routes, config = examples }) {
//     const [section, setSection] = useState(routes.section);
//     const [query, setQuery] = useState("");
//     const [page, setPage] = useState(1);
//     const [refresh, setRefresh] = useState(0);
//     const [data, setData] = useState(null);
//     const [error, setError] = useState("");
//     const [message, setMessage] = useState("");
//     const [selected, setSelected] = useState(null);
//     useEffect(() => {
//         const controller = new AbortController();
//         setError("");
//         setData(null);
//         const timer = setTimeout(() => {
//             const params = new URLSearchParams({ section, page, q: query });
//             json(routes.api + "?" + params, { signal: controller.signal }).then(setData)
//                 .catch(e => { if (!controller.signal.aborted) setError(e.message); });
//         }, 200);
//         return () => { clearTimeout(timer); controller.abort(); };
//     }, [routes, section, query, page, refresh]);
//     function change(next) {
//         setSelected(null);
//         setSection(next);
//         setQuery("");
//         setPage(1);
//         setRefresh(n => n + 1);
//     }
//     function finish(action, warning) {
//         setMessage(warning || { plan: "Toegevoegd aan opnames.", submit: "Ingediend voor controle.",
//             reject: "Terug naar opnames.", approve: "Opgeslagen in Signbank." }[action]);
//         // verwijderd stukje + waarom: blijf op de actieve pagina na indienen of beoordelen.
//         //         change({ plan: "record", submit: "review", reject: "record", approve: "done" }[action]);
//         change(routes.section);
//     }
//     return <Stack className="paired-workspace" spacing={2} sx={{ py: 3 }}>
//         {/* verwijderd stukje + waarom: geef de huidige taak aan.
//         <Typography variant="h4" component="h1">{config.title}</Typography>
//         */}
//         <Typography variant="h4" component="h1">{routes.section === "review" ? "Videocontrole" : "Opnames"} · {config.title}</Typography>
//         {routes.section === "review" && (
//         <Tabs variant="scrollable" value={section} onChange={(_, next) => { setMessage(""); change(next); }}>
//             {Object.entries(sections).map(([key, title]) => <Tab key={key} value={key} label={title} />)}
//         </Tabs>
//         )}
//         <Stack direction="row" spacing={1}>
//             <TextField fullWidth id="paired-search" label="Zoek op gloss of Signbank-ID" value={query}
//                 onChange={e => { setQuery(e.target.value); setPage(1); }} />
//             <Button onClick={() => setRefresh(n => n + 1)}>Vernieuwen</Button>
//         </Stack>
//         {message && <Alert onClose={() => setMessage("")}>{message}</Alert>}
//         {error && <Alert severity="error">{error}</Alert>}
//         {!data && !error && <Typography role="status">Laden…</Typography>}
//         {data?.items.length === 0 && <Typography>Geen resultaten.</Typography>}
//         {data?.items.map(row => <Paper variant="outlined" key={row.id ?? row.signbank_id} sx={{ p: 2 }}>
//             <Stack direction={{ xs: "column", sm: "row" }} spacing={1} alignItems="center">
//                 <Box sx={{ flex: 1 }}>
//                     <Typography variant="subtitle1">{row.gloss} · #{row.signbank_id} {row.label}</Typography>
//                     <Typography>{row.text}</Typography>
//                 </Box>
//                 {row.state !== "saving" && <Button onClick={() => setSelected(section === "done" ?
//                     { gloss: row.gloss, signbank_id: row.signbank_id } : row)}>
//                     {section === "record" ? "Opnemen" : section === "review" ? "Controleren" : "Bekijken"}</Button>}
//             </Stack>
//         </Paper>)}
//         {data?.pages > 1 && <Pagination count={data.pages} page={page} onChange={(_, value) => setPage(value)} />}
//         {selected && data && <PairDialog item={selected} config={config} routes={routes} edit={data.edit}
//             csrf={data.csrf} close={() => setSelected(null)} finish={finish} />}
//     </Stack>;
// }
