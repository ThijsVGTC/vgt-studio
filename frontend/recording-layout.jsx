import React from "react";
// verwijderd stukje + waarom: gebruik dezelfde uitlijning op alle tabbladen.
// import { Paper, Stack, Tab, Tabs, Typography } from "@mui/material";
import { Paper, Stack as MuiStack, Tab, Tabs, Typography } from "@mui/material";

// MUI 9 verwacht deze stijlen in sx, anders belanden ze op het HTML-element.
export function StudioStack({ flexWrap, alignItems, justifyContent, sx = [], ...props }) {
    return <MuiStack {...props} sx={[{ flexWrap, alignItems, justifyContent },
        ...(Array.isArray(sx) ? sx : [sx])]} />;
}
const Stack = StudioStack;

const numbers = new Intl.NumberFormat("nl-BE");

export function RecordingHeading({ data, kind }) {
    return <Stack direction="row" useFlexGap flexWrap="wrap" spacing={1}
        sx={{ alignItems: "center", justifyContent: "space-between" }}>
        <Typography component="h1" variant="h4" fontWeight={700}>Opnames {kind}</Typography>
        <Typography variant="body2">
            <strong>{numbers.format(data.filteredCount)} resultaten</strong>
            {" / "}{numbers.format(data.totalCount)} totaal
        </Typography>
    </Stack>;
}

export function RecordingStatusTabs({ data, onChange, loading }) {
    return <Paper variant="outlined">
        <Tabs value={data.tab} onChange={(_, tab) => onChange(tab)}
            variant="scrollable" scrollButtons="auto" aria-label="Opnamestatus">
            {data.tabs.map(tab => <Tab key={tab.value} value={tab.value}
                disabled={loading} label={`${tab.label} (${numbers.format(tab.count)})`}
                sx={{ textTransform: "none" }} />)}
        </Tabs>
    </Paper>;
}
