import React from "react";
import { Button } from "@mui/material";

// Dezelfde actie voor alle paartypes. De editor verzorgt bevestiging en opslag.
export function PairDeleteButton({ disabled, onClick }) {
    return <Button color="error" variant="text" disabled={disabled}
        onClick={onClick} sx={{ alignSelf: "flex-start" }}>Paar verwijderen</Button>;
}
