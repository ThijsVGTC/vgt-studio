import React from "react";
import { Alert, Button, Paper, Stack, Typography } from "@mui/material";
import { PairDeleteButton } from "./pair-delete-button.jsx";

// De kaart is voor alle paren gelijk. Alleen de bron van de video en de editor verschillen.
export function PairCard({ pair, renderVideo, label, canEdit, disabled, onEdit, onRemove }) {
    return <Paper variant="outlined" sx={{ p: 1.5 }}>
        <Typography variant="subtitle2">
            Paar {pair.pairNumber} · {pair.published ? "Gepubliceerd" : "Intern"}
        </Typography>
        {pair.videos.map(video => <React.Fragment key={video.id}>{renderVideo(video)}</React.Fragment>)}
        {pair.texts.map(note => <Typography key={note.id} sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
            {note.text}
        </Typography>)}
        {pair.ambiguous ? <Alert severity="warning">Controleer de dubbele koppeling in Signbank.</Alert> :
            canEdit && <Stack direction="row" sx={{ flexWrap: "wrap" }}>
                <Button disabled={disabled} onClick={onEdit}>{label} bewerken</Button>
                {onRemove && <PairDeleteButton disabled={disabled} onClick={onRemove} />}
            </Stack>}
    </Paper>;
}

export function PairVideo({ src }) {
    return <video controls playsInline preload="metadata" src={src}
        style={{ display: "block", width: "100%", aspectRatio: "16 / 9", maxHeight: 300,
            objectFit: "contain", background: "#000" }} />;
}
