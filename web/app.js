// Realtime clock
function updateClock() {
    const now = new Date();
    const hours = String(now.getHours()).padStart(2, '0');
    const minutes = String(now.getMinutes()).padStart(2, '0');
    const seconds = String(now.getSeconds()).padStart(2, '0');
    document.getElementById('realtimeClock').innerText = `${hours}:${minutes}:${seconds}`;
}
setInterval(updateClock, 1000);
updateClock();

// Canvas Core Visualizer Animation
const canvas = document.getElementById('coreCanvas');
const ctx = canvas.getContext('2d');
canvas.width = 180;
canvas.height = 180;

let angle = 0;
let pulseFactor = 1;

function drawCore() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;
    const baseRadius = 50 * pulseFactor;

    // Outer spinning ring
    ctx.beginPath();
    ctx.arc(centerX, centerY, baseRadius + 15, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.3)';
    ctx.lineWidth = 2;
    ctx.setLineDash([4, 4]);
    ctx.stroke();
    ctx.setLineDash([]);

    // Middle core ring
    ctx.beginPath();
    ctx.arc(centerX, centerY, baseRadius, 0, Math.PI * 2);
    ctx.strokeStyle = '#0ea5e9';
    ctx.lineWidth = 3;
    ctx.stroke();

    // Inner glowing nodes
    for (let i = 0; i < 5; i++) {
        let rad = angle + (i * Math.PI / 2.5);
        let x = centerX + Math.cos(rad) * (baseRadius - 10);
        let y = centerY + Math.sin(rad) * (baseRadius - 10);
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fillStyle = '#22d3ee';
        ctx.fill();
    }

    angle += 0.02;
    requestAnimationFrame(drawCore);
}
drawCore();

// UI State Updater (Called from Python Backend)
function updateUIState(state, text) {
    const statusText = document.getElementById('coreStatusText');
    const pillText = document.getElementById('pillText');
    const feedLog = document.getElementById('feedLog');

    statusText.innerText = state.toUpperCase();
    pillText.innerText = `TALK TO CODA — ${state.toUpperCase()}`;

    if (text) {
        const timeStr = new Date().toTimeString().split(' ')[0];
        const logItem = document.createElement('div');
        logItem.className = 'log-item';
        logItem.innerText = `[${timeStr}] ${text}`;
        feedLog.appendChild(logItem);
        feedLog.scrollTop = feedLog.scrollHeight;
    }

    if (state === 'listening') {
        pulseFactor = 1.2;
    } else if (state === 'speaking') {
        pulseFactor = 1.3;
    } else {
        pulseFactor = 1.0;
    }
}

// System Monitor Updater (Called periodically from Python)
function updateSystemStats(stats) {
    document.getElementById('cpuVal').innerText = `${stats.cpu}%`;
    document.getElementById('ramVal').innerText = `${stats.ram}%`;
    document.getElementById('diskVal').innerText = `${stats.disk}%`;

    document.getElementById('cpuRing').style.borderTopColor = stats.cpu > 80 ? '#f87171' : '#22d3ee';
    document.getElementById('ramRing').style.borderTopColor = stats.ram > 85 ? '#f87171' : '#22d3ee';
}

// Quick Commands
function runCommand(cmd) {
    if (window.pywebview) {
        window.pywebview.api.execute_command(cmd).then(res => {
            updateUIState('active', res);
        });
    } else {
        console.log("Simulated command:", cmd);
        updateUIState('active', `Executed ${cmd}`);
    }
}

// Talk button bindings
document.getElementById('micBtn').addEventListener('click', () => {
    triggerVoice();
});
document.getElementById('talkPill').addEventListener('click', () => {
    triggerVoice();
});

function triggerVoice() {
    if (window.pywebview) {
        window.pywebview.api.trigger_voice().then(res => {
            console.log("Voice triggered");
        });
    } else {
        updateUIState('listening', 'Simulated listening...');
        setTimeout(() => updateUIState('speaking', 'Halo, ada yang bisa dibantu?'), 2000);
        setTimeout(() => updateUIState('idle', ''), 5000);
    }
}
