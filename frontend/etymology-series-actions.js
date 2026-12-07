export async function postSeriesAction(url, csrfToken, values = {}) {
    let response;
    try {
        response = await fetch(url, {
            method: "POST",
            credentials: "same-origin",
            headers: { Accept: "application/json", "X-CSRFToken": csrfToken },
            body: new URLSearchParams(values),
        });
    } catch {
        throw new Error("Geen bevestiging ontvangen. Controleer de opnamereeksen voordat je opnieuw start.");
    }

    if (!response.headers.get("content-type")?.includes("application/json")) {
        throw new Error("Geen bevestiging ontvangen. Vernieuw de pagina om de reeks te controleren.");
    }

    const result = await response.json();
    if (!response.ok || !result.success || !result.redirectUrl) {
        const failure = new Error(result.error || "De reeksactie is niet bevestigd.");
        failure.knownFailure = result.success === false;
        throw failure;
    }
    return result.redirectUrl;
}
