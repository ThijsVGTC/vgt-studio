import { Tab, Tabs } from "@mui/material";
// verwijderd stukje + waarom: de schermen voor etymologie en voorbeeldzin zijn nu gedeeld.
// import { PairedWorkspace } from "./paired-workspace.jsx";

import React, { useLayoutEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
    AppBar, Button, Menu, MenuItem, Toolbar, Typography,Box,IconButton,Tooltip, ThemeProvider
} from "@mui/material";
import DarkModeOutlined from "@mui/icons-material/DarkModeOutlined";
import LightModeOutlined from "@mui/icons-material/LightModeOutlined";
import VisibilityOutlined from "@mui/icons-material/VisibilityOutlined";
import VisibilityOffOutlined from "@mui/icons-material/VisibilityOffOutlined";
import { studioThemes } from "./studio-theme";
import { createPortal } from "react-dom";
import { SignbankUploadChoice } from "./signbank-upload-choice.jsx";
import { SignbankListControls } from "./signbank-list.jsx";
import { SignbankTable } from "./signbank-table.jsx";
import { SignbankCreateDialog } from "./signbank-create-dialog.jsx";
import { SignbankEditDialog } from "./signbank-edit-dialog.jsx";
import { RecordingList } from "./recording-list.jsx";
import { EtymologyList } from "./etymology-list.jsx";
import { StudioNotifications } from "./studio-notifications.jsx";
import { EtymologyRecordingList } from "./etymology-recording-list.jsx";
import { EtymologyRecordingScreen,} from "./etymology-recording-screen.jsx";
import { EtymologySeriesReport } from "./etymology-series-report.jsx";
import { EtymologyBulkUpload } from "./etymology-bulk-upload.jsx";
import { EtymologyVideoReview } from "./etymology-video-review.jsx";

const mount = document.getElementById("studio-react-header");
const links = mount.dataset;

// De drie controles behouden hun eigen URL, filters en terugknop.
function RecordingTabs({ view }) {
    const current = view === "examples_record" ? 2 : view === "etymology_recording_list" ? 1 : 0;
    return <Tabs value={current} variant="scrollable" aria-label="Opnames"
        sx={{ mb: 3, borderBottom: 1, borderColor: "divider" }}>
        <Tab component="a" label="Gebaar" href={links.recordings} />
        <Tab component="a" label="Etymologie" href={links.etymologyRecordings} />
        <Tab component="a" label="Voorbeeldzin" href={links.examplesRecord} />
    </Tabs>;
}

function ReviewTabs({ view }) {
    const current = view === "examples_review" ? 1 : view === "etymology_video_review" ? 2 : 0;
    return <Tabs value={current} variant="scrollable" aria-label="Videocontrole"
        sx={{ mb: 3, borderBottom: 1, borderColor: "divider" }}>
        <Tab component="a" label="Gebaar" href={links.review} />
        <Tab component="a" label="Voorbeeldzin" href={links.examplesReview} />
        <Tab component="a" label="Etymologie" href={links.etymologyReview} />
    </Tabs>;
}

function NavMenu({ label, items, active = false }) {
    const [anchor, setAnchor] = useState(null);
    const menuId = `studio-menu-${label.toLowerCase()}`;

    return (
        <>
            <Button
                color="inherit"
                aria-haspopup="menu"
                aria-expanded={Boolean(anchor)}
                aria-controls={anchor ? menuId : undefined}
                onClick={(event) => setAnchor(event.currentTarget)}
                sx={{ bgcolor: active ? "rgba(255,255,255,.18)" : undefined }}
            >
                {label} ▾
            </Button>

            <Menu
                id={menuId}
                anchorEl={anchor}
                open={Boolean(anchor)}
                onClose={() => setAnchor(null)}
            >
                {items.map(([name, href, current]) => (
                    <MenuItem
                        key={href}
                        component="a"
                        href={href}
                        selected={Boolean(current)}
                        aria-current={current ? "page" : undefined}
                    >
                        {name}
                    </MenuItem>
                ))}
            </Menu>
        </>
    );
}

class UploadChoiceBoundary extends React.Component {
    state = { failed: false };

    static getDerivedStateFromError() {
        return { failed: true };
    }

    componentDidCatch(error) {
        console.error("Signbank-uploadkeuze:", error);
    }

    render() {
        return this.state.failed ? null : this.props.children;
    }
}

function SignbankListControlsMount({ mount, highContrast }) {
    const data = JSON.parse(
        document.getElementById("signbank-filter-data").textContent
    );

    return (
        <SignbankListControls
            data={data}
            listUrl={mount.dataset.listUrl}
            totalCount={Number(mount.dataset.totalCount)}
            highContrast={highContrast}
        />
    );
}

function StudioHeader() {
    const [dark, setDark] = useState(
        () => localStorage.getItem("vgt-studio-theme") === "dark"
    );
    const [reading, setReading] = useState(
        () => localStorage.getItem("vgt-studio-reading") === "true"
    );

    useLayoutEffect(() => {
        const page = document.documentElement;
        page.dataset.theme = dark ? "dark" : "light";
        page.dataset.fontSize = reading ? "contrast" : "normal";
        page.dataset.readingMode = String(reading);

        localStorage.setItem("vgt-studio-theme", page.dataset.theme);
        localStorage.setItem("vgt-studio-reading", String(reading));
    }, [dark, reading]);

    const view = links.view || "";
    const signbankActive =
        view.startsWith("signbank_") && !view.startsWith("signbank_export");
    const gebarometerActive = view.startsWith("gebarometer:");
    const themeLabel = dark ? "Lichte modus" : "Donkere modus";
    const iconSx = {
        width: 44,
        height: 44,
        "& .MuiSvgIcon-root": { fontSize: "1.125rem" },
    };

    const theme = studioThemes[reading ? "contrast" : dark ? "dark" : "light"];
    const displayUsername = (links.username ?? "").replace(
        /^./u,
        (letter) => letter.toLocaleUpperCase("nl-BE")
    );
    const signbankCreate = document.getElementById("signbank-react-create");
    const signbankControls = document.getElementById("signbank-react-controls");
    const signbankTable = document.getElementById("signbank-react-table");
    const signbankDetail = document.getElementById("signbank-react-detail");
    const recordingList = document.getElementById("recordings-react-list");
    const recordingTabs = document.getElementById("recording-tabs");
    const reviewTabs = document.getElementById("video-review-tabs");
    const pairedRoot = document.getElementById("paired-content-root");
    const etymologyRecordings = document.getElementById("etymology-recordings-react-list");
    const etymologyList = document.getElementById("etymology-react-list");
    const etymologyRecordingScreen = document.getElementById("etymology-recording-react-screen");
    const etymologySeriesReport = document.getElementById("etymology-series-react-report");
    const etymologyBulkUpload = document.getElementById("etymology-bulk-upload-react");
    const glossReview = document.getElementById("gloss-review-root");
    const etymologyVideoReview = document.getElementById("etymology-video-review-react");

    return (
        <ThemeProvider theme={theme}>
                        <AppBar
                position="static"
                elevation={0}
                sx={{ bgcolor: reading ? "#000000" : "#313f69" }}
            >
                <Toolbar
                    disableGutters
                    sx={{
                        flexDirection: "row",
                        alignItems: "center",
                        py: 1,
                        minHeight: 72,
                    }}
                >
                    <Box
                        className="container"
                        sx={{
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            flexWrap: "wrap",
                            gap: 1.5,
                        }}
                    >
                        <Button
                            href={links.home}
                            color="inherit"
                            sx={{
                                fontWeight: 700,
                                flexShrink: 0,
                                whiteSpace: "nowrap",
                            }}
                        >
                            VGT STUDIO
                        </Button>

                        <Box
                            sx={{
                                ml: "auto",
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "flex-end",
                                flexWrap: "wrap",
                                gap: 1,
                            }}
                        >
                            <Box
                                component="nav"
                                aria-label="Hoofdnavigatie"
                                sx={{
                                    display: "flex",
                                    alignItems: "center",
                                    flexWrap: "wrap",
                                    gap: 0.5,
                                }}
                            >
                                <NavMenu
                                    label="Signbank"
                                    active={signbankActive}
                                    items={[
                                        [
                                            "Signbank",
                                            links.signbank,
                                            view === "signbank_list",
                                        ],
                                        [
                                            "Etymologie",
                                            links.etymology,
                                            view === "signbank_etymology_list",
                                        ],
                                        ["Voorbeeldzinnen", links.examples, view === "signbank_examples"],
                                        [
                                            "Stats",
                                            links.stats,
                                            view === "signbank_stats",
                                        ],
                                    ]}
                                />

                                <NavMenu
                                    label="Opnames"
                                    active={!signbankActive && !gebarometerActive}
                                    items={[
                                        [
                                            "Opnames",
                                            links.recordings,
                                            // verwijderd stukje + waarom: één link voor opnames en één gezamenlijke bulk-upload.
                                            //                                             view === "recording_list",
                                            //                                         ],
                                            //                                         [
                                            //                                             "Etymologie",
                                            //                                             links.etymologyRecordings,
                                            //                                             view === "etymology_recording_list",
                                            //                                         ],
                                            //                                         ["Voorbeeldzinnen", links.examplesRecord, view === "examples_record"],
                                            //                                         [
                                            //                                             "Bulk-upload etymologie",
                                            //                                             links.etymologyBulkUpload,
                                            //                                             view === "etymology_bulk_upload",
                                            //                                         ],
                                            ["recording_list", "etymology_recording_list", "examples_record"].includes(view),
                                        ],
                                        ["Bulk-upload", links.bulkUpload, ["paired_bulk", "etymology_bulk_upload"].includes(view)],
                                        [
                                            "Opnamereeksen",
                                            links.series,
                                            view === "recording_series_list",
                                        ],
                                        [
                                            "Videocontrole",
                                            links.review,
                                            // verwijderd stukje + waarom: één menulink voor alle soorten videocontrole.
                                            //                                             view === "video_review_overview",
                                            //                                         ],
                                            //                                         [
                                            //                                             "Videocontrole etymologie",
                                            //                                             links.etymologyReview,
                                            //                                             view === "etymology_video_review",
                                            //                                         ],
                                            //                                         ["Videocontrole voorbeeldzinnen", links.examplesReview, view === "examples_review"],
                                            ["video_review_overview", "video_review", "video_review_item",
                                                "etymology_video_review", "examples_review"].includes(view),
                                        ],
                                        [
                                            "Signbank Export",
                                            links.export,
                                            view === "signbank_export_preview",
                                        ],
                                    ]}
                                />

                                <Button
                                    href={links.gebarometer}
                                    color="inherit"
                                    aria-current={
                                        view === "gebarometer:overview"
                                            ? "page"
                                            : undefined
                                    }
                                    sx={{
                                        whiteSpace: "nowrap",
                                        bgcolor: gebarometerActive
                                            ? "rgba(255,255,255,.18)"
                                            : undefined,
                                    }}
                                >
                                    Gebarometer
                                </Button>
                            </Box>

                            <Box
                                sx={{
                                    display: "flex",
                                    alignItems: "center",
                                    flexWrap: "nowrap",
                                    flexShrink: 0,
                                    gap: 0.5,
                                    whiteSpace: "nowrap",
                                }}
                            >
                                <Tooltip title={themeLabel}>
                                    <IconButton
                                        color="inherit"
                                        aria-label={themeLabel}
                                        sx={iconSx}
                                        onClick={() => setDark(!dark)}
                                    >
                                        {dark
                                            ? <LightModeOutlined />
                                            : <DarkModeOutlined />}
                                    </IconButton>
                                </Tooltip>

                                <Tooltip
                                    title={
                                        reading
                                            ? "Hoog contrast uitschakelen"
                                            : "Hoog contrast inschakelen"
                                    }
                                >
                                    <IconButton
                                        color="inherit"
                                        aria-label="Leesmodus"
                                        aria-pressed={reading}
                                        onClick={() => setReading(!reading)}
                                        sx={{
                                            ...iconSx,
                                            ...(reading && {
                                                bgcolor: "#FFE500",
                                                color: "#000000",
                                                "&:hover": {
                                                    bgcolor: "#FFF36A",
                                                },
                                            }),
                                        }}
                                    >
                                        {reading
                                            ? <VisibilityOffOutlined />
                                            : <VisibilityOutlined />}
                                    </IconButton>
                                </Tooltip>

                                <Box
                                    role="group"
                                    aria-label="Account"
                                    sx={{
                                        display: "flex",
                                        alignItems: "center",
                                        flexWrap: "nowrap",
                                        flexShrink: 0,
                                        gap: 1,
                                        ml: 0.5,
                                        pl: 1,
                                        borderLeft:
                                            "1px solid rgba(255,255,255,.35)",
                                    }}
                                >
                                    <StudioNotifications
                                        dataUrl={links.notificationsUrl}
                                        username={displayUsername}
                                    />

                                    <Button
                                        type="submit"
                                        form="studio-react-logout"
                                        variant="contained"
                                        disableElevation
                                        size="small"
                                        sx={{
                                            whiteSpace: "nowrap",
                                            bgcolor: reading
                                                ? "#FFE500"
                                                : "#6379AB",
                                            color: reading ? "#000" : "#fff",
                                            "&:hover": {
                                                bgcolor: reading
                                                    ? "#FFF36A"
                                                    : "#7287B8",
                                            },
                                        }}
                                    >
                                        Uitloggen
                                    </Button>
                                </Box>
                            </Box>
                        </Box>
                    </Box>
                </Toolbar>
            </AppBar>

            {signbankCreate && createPortal(
                <UploadChoiceBoundary>
                    <SignbankCreateDialog mount={signbankCreate} highContrast={reading} />
                </UploadChoiceBoundary>,
                signbankCreate
            )}

            {signbankControls && createPortal(
                <UploadChoiceBoundary>
                    <SignbankListControlsMount
                        mount={signbankControls}
                        highContrast={reading}
                    />
                </UploadChoiceBoundary>,
                signbankControls
            )}

            {signbankTable && createPortal(
                <UploadChoiceBoundary>
                    <SignbankTable listUrl={signbankTable.dataset.listUrl} addRecordingsUrl={signbankTable.dataset.addRecordingsUrl} csrfToken={signbankTable.dataset.csrfToken}/>
                </UploadChoiceBoundary>,
                signbankTable
            )}

            {signbankDetail && createPortal(
                <SignbankEditDialog
                    page
                    listUrl={signbankDetail.dataset.listUrl}
                    row={{
                        id: signbankDetail.dataset.entryId,
                        gloss: signbankDetail.dataset.gloss,
                        detailUrl: signbankDetail.dataset.detailUrl,
                    }}
                />,
                signbankDetail
            )}

            {/* Gedeelde React-werkruimte voor opname en controle. */}
            {/* verwijderd stukje + waarom: de lijst gebruikt dezelfde tabel als etymologie.
            {pairedRoot && createPortal(<PairedWorkspace routes={pairedRoot.dataset} />, pairedRoot)}
            */}
            {recordingTabs && createPortal(<RecordingTabs view={view} />, recordingTabs)}
            {reviewTabs && createPortal(<ReviewTabs view={view} />, reviewTabs)}
            {/* verwijderd stukje + waarom: beide typen gebruiken dezelfde schermen met eigen gegevens.
            {pairedRoot && createPortal(pairedRoot.dataset.section === "list"
                ? <EtymologyList examples dataUrl={pairedRoot.dataset.table} listUrl={pairedRoot.dataset.list} />
                : <PairedWorkspace routes={pairedRoot.dataset} />, pairedRoot)}
            */}
            {pairedRoot && createPortal(pairedRoot.dataset.section === "list"
                ? <EtymologyList examples dataUrl={pairedRoot.dataset.table} listUrl={pairedRoot.dataset.list} />
                : pairedRoot.dataset.section === "record"
                    ? <EtymologyRecordingList dataUrl={pairedRoot.dataset.recordings} listUrl={links.examplesRecord} />
                    : <EtymologyVideoReview dataUrl={pairedRoot.dataset.review} listUrl={links.examplesReview} />, pairedRoot)}
            {etymologyList && createPortal(
                <EtymologyList
                    dataUrl={etymologyList.dataset.apiUrl}
                    listUrl={etymologyList.dataset.listUrl}
                />,
                etymologyList
            )}

            {etymologyRecordings && createPortal(
                <EtymologyRecordingList
                    dataUrl={etymologyRecordings.dataset.apiUrl}
                    listUrl={etymologyRecordings.dataset.listUrl}
                />,
                etymologyRecordings
            )}

            {etymologyRecordingScreen && createPortal(
                <EtymologyRecordingScreen
                    dataUrl={etymologyRecordingScreen.dataset.apiUrl}
                />,
                etymologyRecordingScreen
            )}

            {etymologySeriesReport && createPortal(
                <EtymologySeriesReport
                    dataUrl={etymologySeriesReport.dataset.apiUrl}
                />,
                etymologySeriesReport
            )}

            {etymologyBulkUpload && createPortal(
                <EtymologyBulkUpload
                    dataUrl={etymologyBulkUpload.dataset.apiUrl}
                />,
                etymologyBulkUpload
            )}

            {glossReview && createPortal(
                <EtymologyVideoReview dataUrl={glossReview.dataset.apiUrl} listUrl={glossReview.dataset.listUrl} />,
                glossReview
            )}
            {etymologyVideoReview && createPortal(
                <EtymologyVideoReview
                    dataUrl={etymologyVideoReview.dataset.apiUrl}
                    listUrl={etymologyVideoReview.dataset.listUrl}
                />,
                etymologyVideoReview
            )}

            {recordingList && createPortal(
            <RecordingList
                dataUrl={recordingList.dataset.apiUrl}
                // verwijderd stukje + waarom: opnames delen het Studio-thema.
                //                 mode={reading ? "contrast" : dark ? "dark" : "light"}

            />,
            recordingList
            )}
        </ThemeProvider>
    );
}

createRoot(mount).render(<StudioHeader />);