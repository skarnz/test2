const API = '';
let categoryChart = null;
let delegationChart = null;

const NAVY = '#1B2A4A';
const RED = '#B22222';
const RED_DARK = '#8B1A1A';
const BLUE = '#2D5DAA';

function formatTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) + ', ' +
           d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
}

function formatCycle(mins) {
    if (mins == null) return '—';
    const h = Math.floor(mins / 60);
    const m = Math.round(mins % 60);
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m`;
}

function badge(category) {
    const labels = {
        routine_question: 'Routine',
        appointment_request: 'Appointment',
        complaint: 'Complaint',
        requires_judgment: 'Judgment',
        unclassified: 'Unclassified'
    };
    return `<span class="badge badge-${category}">${labels[category] || category}</span>`;
}

function truncate(text, len) {
    return text.length > len ? text.substring(0, len) + '...' : text;
}

async function resolveVoicemail(id, btn) {
    btn.disabled = true;
    btn.textContent = 'Resolving...';
    try {
        const res = await fetch(`${API}/voicemails/${id}/resolve`, { method: 'POST' });
        if (res.ok) {
            const row = btn.closest('tr');
            row.style.transition = 'opacity 0.3s, transform 0.3s';
            row.style.opacity = '0';
            row.style.transform = 'translateX(20px)';
            setTimeout(() => loadAll(), 400);
        }
    } catch (e) {
        btn.disabled = false;
        btn.textContent = 'Mark Resolved';
    }
}

async function loadQueue() {
    const res = await fetch(`${API}/voicemails?status=pending`);
    const data = await res.json();
    const tbody = document.getElementById('queue-body');
    const empty = document.getElementById('queue-empty');
    document.getElementById('queue-count').textContent = `${data.length} pending`;

    if (data.length === 0) {
        tbody.innerHTML = '';
        empty.style.display = 'block';
        return;
    }
    empty.style.display = 'none';
    tbody.innerHTML = data.map(vm => `
        <tr>
            <td class="time">${formatTime(vm.received_at)}</td>
            <td class="caller">${vm.caller_number}</td>
            <td>${badge(vm.category)}</td>
            <td class="transcript">${truncate(vm.transcription, 80)}</td>
            <td class="duration">${vm.duration_seconds ? vm.duration_seconds + 's' : '—'}</td>
            <td><button class="btn-resolve" onclick="resolveVoicemail(${vm.id}, this)">Mark Resolved</button></td>
        </tr>
    `).join('');
}

async function loadResolved() {
    const res = await fetch(`${API}/voicemails?status=resolved`);
    const data = await res.json();
    const tbody = document.getElementById('resolved-body');
    const empty = document.getElementById('resolved-empty');
    document.getElementById('resolved-count').textContent = `${data.length} resolved`;

    if (data.length === 0) {
        tbody.innerHTML = '';
        empty.style.display = 'block';
        return;
    }
    empty.style.display = 'none';
    tbody.innerHTML = data.map(vm => `
        <tr>
            <td class="caller">${vm.caller_number}</td>
            <td>${badge(vm.category)}</td>
            <td class="time">${formatTime(vm.received_at)}</td>
            <td class="time">${formatTime(vm.resolved_at)}</td>
            <td class="cycle">${formatCycle(vm.cycle_time_mins)}</td>
        </tr>
    `).join('');
}

async function loadAnalytics() {
    const res = await fetch(`${API}/analytics/weekly`);
    const data = await res.json();

    document.getElementById('stat-total').textContent = data.total_voicemails;
    document.getElementById('stat-delegation').textContent = data.delegation_pct + '%';
    document.getElementById('stat-cycle').textContent = data.avg_cycle_time_mins ? formatCycle(data.avg_cycle_time_mins) : '—';
    document.getElementById('stat-pending').textContent = data.pending_count;
    document.getElementById('stat-resolved-detail').textContent = `resolved this week: ${data.resolved_count}`;

    const ws = new Date(data.week_start + 'T00:00:00');
    const we = new Date(data.week_end + 'T00:00:00');
    document.getElementById('meta-week').textContent =
        `${ws.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })} — ${we.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}`;

    const rec = document.getElementById('recommendation');
    if (data.delegation_pct >= 60) {
        rec.classList.add('show');
    } else {
        rec.classList.remove('show');
    }

    renderCategoryChart(data.category_breakdown);
    renderDelegationChart(data);
}

function renderCategoryChart(breakdown) {
    const labels = {
        routine_question: 'Routine Questions',
        appointment_request: 'Appointments',
        complaint: 'Complaints',
        requires_judgment: 'Requires Judgment',
        unclassified: 'Unclassified'
    };
    const colors = {
        routine_question: BLUE,
        appointment_request: '#2D8B4E',
        complaint: RED,
        requires_judgment: '#D97706',
        unclassified: '#9CA3AF'
    };

    const order = ['routine_question', 'appointment_request', 'complaint', 'requires_judgment', 'unclassified'];
    const cats = order.filter(c => breakdown[c]);
    const chartLabels = cats.map(c => labels[c]);
    const chartData = cats.map(c => breakdown[c]);
    const chartColors = cats.map(c => colors[c]);

    if (categoryChart) categoryChart.destroy();
    const ctx = document.getElementById('categoryChart').getContext('2d');
    categoryChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: chartLabels,
            datasets: [{
                data: chartData,
                backgroundColor: chartColors,
                borderRadius: 6,
                barThickness: 30,
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: NAVY,
                    titleFont: { family: 'Inter', weight: '600' },
                    bodyFont: { family: 'Inter' },
                    padding: 10,
                    cornerRadius: 6,
                }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    ticks: { stepSize: 1, font: { family: 'Inter', size: 11, weight: '500' }, color: '#5A6578' },
                    grid: { color: '#f1f3f5' }
                },
                y: {
                    grid: { display: false },
                    ticks: { font: { family: 'Inter', size: 12, weight: '600' }, color: NAVY }
                }
            }
        }
    });
}

function renderDelegationChart(data) {
    const delegatable = Math.round(data.delegation_pct);
    const ownerRequired = 100 - delegatable;

    if (delegationChart) delegationChart.destroy();
    const ctx = document.getElementById('delegationChart').getContext('2d');
    delegationChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Delegatable', 'Owner Required'],
            datasets: [{
                data: [delegatable, ownerRequired],
                backgroundColor: [BLUE, RED],
                borderWidth: 0,
                spacing: 3,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            cutout: '65%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 16,
                        usePointStyle: true,
                        pointStyle: 'circle',
                        font: { family: 'Inter', size: 12, weight: '600' },
                        color: NAVY
                    }
                },
                tooltip: {
                    backgroundColor: NAVY,
                    titleFont: { family: 'Inter', weight: '600' },
                    bodyFont: { family: 'Inter' },
                    padding: 10,
                    cornerRadius: 6,
                    callbacks: {
                        label: function(ctx) { return ctx.label + ': ' + ctx.raw + '%'; }
                    }
                }
            }
        },
        plugins: [{
            id: 'centerText',
            afterDraw(chart) {
                const { ctx, chartArea } = chart;
                const centerX = (chartArea.left + chartArea.right) / 2;
                const centerY = (chartArea.top + chartArea.bottom) / 2;
                ctx.save();
                ctx.font = "bold 28px 'Inter', sans-serif";
                ctx.fillStyle = NAVY;
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(delegatable + '%', centerX, centerY - 8);
                ctx.font = "600 11px 'Inter', sans-serif";
                ctx.fillStyle = '#5A6578';
                ctx.fillText('delegatable', centerX, centerY + 14);
                ctx.restore();
            }
        }]
    });
}

async function loadAll() {
    await Promise.all([loadQueue(), loadResolved(), loadAnalytics()]);
}

loadAll();
setInterval(loadAll, 15000);
