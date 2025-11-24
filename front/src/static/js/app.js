async function callJson(url, options = {}) {
    const res = await fetch(url, {
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        },
        ...options
    });
    const text = await res.text();
    let body = text;
    try {
        body = JSON.parse(text);
    } catch (e) {
        // pas grave
    }
    return { status: res.status, body };
}

document.addEventListener("DOMContentLoaded", () => {
    const btnSession = document.getElementById("btn-start-session");
    const btnSendMcp = document.getElementById("btn-send-mcp");

    if (btnSession) {
        btnSession.addEventListener("click", async () => {
            const out = document.getElementById("session-result");
            out.textContent = "Appel en cours...";
            try {
                const res = await callJson("/api/mcp/session");
                out.textContent = JSON.stringify(res, null, 2);
            } catch (e) {
                out.textContent = "Erreur: " + e;
            }
        });
    }

    if (btnSendMcp) {
        btnSendMcp.addEventListener("click", async () => {
            const out = document.getElementById("mcp-result");
            const payloadArea = document.getElementById("mcp-payload");

            let payload;
            try {
                payload = JSON.parse(payloadArea.value);
            } catch (e) {
                out.textContent = "Payload JSON invalide: " + e;
                return;
            }

            out.textContent = "Appel en cours...";
            try {
                const res = await callJson("/api/mcp/forward", {
                    method: "POST",
                    body: JSON.stringify(payload)
                });
                out.textContent = JSON.stringify(res, null, 2);
            } catch (e) {
                out.textContent = "Erreur: " + e;
            }
        });
    }
});
