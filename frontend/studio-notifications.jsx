import React, { useEffect, useRef, useState } from "react";
import {
    Alert, Badge, Box, Button, CircularProgress, Divider,
    List, ListItemButton, ListItemText, Pagination,
    Popover, Stack, Typography,
} from "@mui/material";
import NotificationsNoneOutlined from "@mui/icons-material/NotificationsNoneOutlined";

const dateFormat = new Intl.DateTimeFormat("nl-BE", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "Europe/Brussels",
});

export function StudioNotifications({ dataUrl, username }) {
    const [anchor, setAnchor] = useState(null);
    const [data, setData] = useState(null);
    const [page, setPage] = useState(1);
    const [reload, setReload] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [opening, setOpening] = useState(false);
    const openingRef = useRef(false);

    useEffect(() => {
        let active = true;
        let controller;

        async function load() {
            controller?.abort();
            controller = new AbortController();
            const request = controller;

            setLoading(true);

            try {
                const target = new URL(dataUrl, window.location.href);
                target.searchParams.set("page", String(page));

                const response = await fetch(target.href, {
                    credentials: "same-origin",
                    cache: "no-store",
                    headers: { Accept: "application/json" },
                    signal: request.signal,
                });

                if (
                    !response.ok ||
                    !response.headers.get("content-type")
                        ?.includes("application/json")
                ) {
                    throw new Error(
                        "Meldingen ophalen mislukt. " +
                        "Controleer of je nog aangemeld bent."
                    );
                }

                const result = await response.json();

                if (!Array.isArray(result.items)) {
                    throw new Error("Onvolledige meldingen ontvangen.");
                }

                if (active && !request.signal.aborted) {
                    setData(result);
                    setError("");
                }
            } catch (failure) {
                if (active && !request.signal.aborted) {
                    setError(
                        failure.message || "Meldingen ophalen mislukt."
                    );
                }
            } finally {
                if (active && !request.signal.aborted) {
                    setLoading(false);
                }
            }
        }

        load();

        const interval = window.setInterval(() => {
            if (document.visibilityState === "visible") {
                load();
            }
        }, 30000);

        return () => {
            active = false;
            controller?.abort();
            window.clearInterval(interval);
        };
    }, [dataUrl, page, reload]);

    function openMenu(event) {
        setAnchor(event.currentTarget);
        setReload((value) => value + 1);
    }

    async function openNotification(item) {
        if (!data || openingRef.current) return;

        openingRef.current = true;
        setOpening(true);
        setError("");

        try {
            const response = await fetch(item.readUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": data.csrfToken,
                },
            });

            if (
                !response.ok ||
                !response.headers.get("content-type")
                    ?.includes("application/json")
            ) {
                throw new Error("Melding openen mislukt.");
            }

            const result = await response.json();

            if (!result.success) {
                throw new Error("Melding openen mislukt.");
            }

            window.location.assign(item.targetUrl);
        } catch (failure) {
            setError(
                failure.message || "Melding openen mislukt."
            );
        } finally {
            openingRef.current = false;
            setOpening(false);
        }
    }

    const unreadCount = data?.unreadCount ?? 0;

    return (
        <>
            <Badge
                badgeContent={unreadCount}
                color="error"
                max={99}
                overlap="rectangular"
            >
                <Button
                    color="inherit"
                    startIcon={<NotificationsNoneOutlined />}
                    onClick={openMenu}
                    aria-haspopup="dialog"
                    aria-expanded={Boolean(anchor)}
                    aria-label={`${username}, ${unreadCount} ongelezen meldingen`}
                    sx={{ textTransform: "none", fontSize: "0.8125rem" }}
                >
                    {username}
                </Button>
            </Badge>

            <Popover
                open={Boolean(anchor)}
                anchorEl={anchor}
                onClose={() => setAnchor(null)}
                anchorOrigin={{
                    vertical: "bottom",
                    horizontal: "right",
                }}
                transformOrigin={{
                    vertical: "top",
                    horizontal: "right",
                }}
                slotProps={{
                    paper: {
                        role: "dialog",
                        "aria-label": "Meldingen",
                        sx: {
                            width: 420,
                            maxWidth: "calc(100vw - 24px)",
                        },
                    },
                }}
            >
                <Stack direction="row" spacing={1}
                       alignItems="center" sx={{ p: 2 }}>
                    <Typography component="h2" variant="h6"
                                fontWeight={700}>
                        Meldingen
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                        {unreadCount} ongelezen
                    </Typography>
                    {loading && <CircularProgress size={18} />}
                </Stack>

                <Divider />

                {error && (
                    <Alert
                        severity="error"
                        sx={{ m: 1 }}
                        action={
                            <Button color="inherit"
                                    onClick={() =>
                                        setReload((value) => value + 1)
                                    }>
                                Opnieuw
                            </Button>
                        }
                    >
                        {error}
                    </Alert>
                )}

                {data?.items.length === 0 && (
                    <Typography sx={{ p: 2 }}>
                        Je hebt nog geen meldingen.
                    </Typography>
                )}

                <List disablePadding sx={{
                    maxHeight: "55vh",
                    overflowY: "auto",
                }}>
                    {(data?.items ?? []).map((item) => (
                        <ListItemButton
                            key={item.id}
                            disabled={opening}
                            onClick={() => openNotification(item)}
                            sx={{
                                alignItems: "flex-start",
                                borderLeft: "4px solid",
                                borderLeftColor: item.isRead
                                    ? "transparent"
                                    : "primary.main",
                                bgcolor: item.isRead
                                    ? "transparent"
                                    : "action.selected",
                            }}
                        >
                            <ListItemText
                                primary={item.message}
                                secondary={
                                    `Paar ${item.pairNumber ?? "onbekend"} · ` +
                                    dateFormat.format(new Date(item.createdAt))
                                }
                                slotProps={{
                                    primary: {
                                        fontWeight: item.isRead ? 400 : 700,
                                    },
                                }}
                            />
                        </ListItemButton>
                    ))}
                </List>

                {data && data.pageCount > 1 && (
                    <Box sx={{ display: "flex",
                               justifyContent: "center", p: 1.5 }}>
                        <Pagination
                            count={data.pageCount}
                            page={data.page}
                            disabled={loading || opening}
                            onChange={(_, value) => setPage(value)}
                            size="small"
                        />
                    </Box>
                )}
            </Popover>
        </>
    );
}