// === Send Movement Commands ===
async function sendCommand(cmd) {
    try {
        await fetch('/move', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: cmd }),
            keepalive: true
        });
    } catch (err) {
        console.error("Error sending command:", err);
    }
}

// === Hold to Drive ===
// Repeat the command while a button is held. The rover stops by itself if these
// stop arriving, so losing WiFi can't leave it driving.
let holdTimer = null;

function hold(cmd) {
    release(false);
    sendCommand(cmd);
    if (cmd !== 'stop') holdTimer = setInterval(() => sendCommand(cmd), 300);
}

function release(sendStop = true) {
    const wasHolding = holdTimer !== null;
    clearInterval(holdTimer);
    holdTimer = null;
    if (sendStop && wasHolding) sendCommand('stop');
}

// === Bind Movement Buttons ===
window.addEventListener('DOMContentLoaded', () => {
    const buttons = document.querySelectorAll('.btn');
    buttons.forEach(btn => {
        const cmd = btn.dataset.cmd;

        // Mouse
        btn.addEventListener('mousedown', () => hold(cmd));
        btn.addEventListener('mouseup', () => release());
        btn.addEventListener('mouseleave', () => release());

        // Touch
        btn.addEventListener('touchstart', e => {
            e.preventDefault();
            hold(cmd);
        });
        btn.addEventListener('touchend', e => {
            e.preventDefault();
            release();
        });
        btn.addEventListener('touchcancel', () => release());
    });

    // Keyboard
    document.addEventListener('keydown', e => {
        const map = { ArrowUp:'forward', ArrowDown:'backward', ArrowLeft:'left', ArrowRight:'right' };
        if (map[e.key] && !e.repeat) hold(map[e.key]);
    });
    document.addEventListener('keyup', e => {
        if (['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)) release();
    });

    window.addEventListener('blur', () => release());

    // Live video comes from MediaMTX on the same Pi
    document.getElementById('video').src = `http://${location.hostname}:8889/cam`;

    // System Buttons
    document.getElementById('statusBtn').addEventListener('click', getStatus);
});

// === Get System Status ===
async function getStatus() {
    const list = document.getElementById('statusList');
    list.innerHTML = "<li>Loading...</li>";
    try {
        const res = await fetch('/status');
        const data = await res.json();
        list.innerHTML = "";
        for (const [key, value] of Object.entries(data)) {
            const li = document.createElement("li");
            li.textContent = `${key}: ${value}`;
            list.appendChild(li);
        }
    } catch (err) {
        list.innerHTML = `<li style="color:#ff4444">Error fetching status</li>`;
    }
}

// === Reboot Pi ===
async function rebootPi() {
    if (confirm("Reboot Raspberry Pi?")) {
        await fetch('/reboot', { method: 'POST' });
        alert("Rebooting... connection will drop briefly.");
    }
}

// === Shutdown Pi ===
async function shutdownSystem() {
    if (confirm("⚠️ Shutdown Raspberry Pi?")) {
        await fetch('/shutdown', { method: 'POST' });
        alert("Shutting down. You will lose connection shortly.");
    }
}
// === GPS Ping ===
async function pingLocation() {
    const gpsBox = document.getElementById('gpsData');
    gpsBox.textContent = "Pinging...";
    try {
        const res = await fetch('/ping');
        const data = await res.json();
        const g = data.gps_data;
        gpsBox.textContent =
`Fix: ${g.fix}
Lat: ${g.latitude}
Lon: ${g.longitude}
Alt: ${g.altitude}
Satellites: ${g.satellites}`;
    } catch (err) {
        gpsBox.textContent = "Error: Unable to fetch GPS data.";
    }
}

window.addEventListener('DOMContentLoaded', () => {
    const pingBtn = document.getElementById('pingBtn');
    if (pingBtn) pingBtn.addEventListener('click', pingLocation);
});
