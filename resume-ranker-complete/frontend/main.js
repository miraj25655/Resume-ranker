// --- Global State ---
console.log("main.js script started loading");
const API_BASE = 'http://localhost:5000/api';
let authToken = localStorage.getItem('token');
let currentUser = {};
let currentSessionId = localStorage.getItem('currentSessionId');

try {
    currentUser = JSON.parse(localStorage.getItem('user') || '{}');
    console.log("Loaded current user:", currentUser);
} catch (e) {
    console.error("Failed to parse user from localStorage", e);
    currentUser = {};
}

// --- Initialization ---
document.addEventListener('DOMContentLoaded', () => {
    console.log("ResumeRank DOM fully loaded and parsed");
    checkAuth();
    initTabNavigation();
    initUploadZone();
    initExportBtn();
    updateUIFromUser();
    
    // Auto-switch to dashboard on load
    switchTab('dashboard');
});

// --- Auth Check ---
function checkAuth() {
    const isDashboard = window.location.pathname.includes('dashboard.html');
    console.log(`Checking auth for ${window.location.pathname}, token present: ${!!authToken}`);
    if (isDashboard && !authToken) {
        console.warn("Unauthorized access to dashboard, redirecting...");
        window.location.href = 'login.html';
    }
}

function updateUIFromUser() {
    const nameInput = document.querySelector('#settings-content input[type="text"]');
    const emailInput = document.querySelector('#settings-content input[type="email"]');
    if (nameInput && currentUser.name) nameInput.value = currentUser.name;
    if (emailInput && currentUser.email) emailInput.value = currentUser.email;
}

// --- Tab Navigation ---
function initTabNavigation() {
    const tabs = document.querySelectorAll('.nav-item[data-tab]');
    console.log(`Found ${tabs.length} navigation tabs`);
    tabs.forEach(tab => {
        tab.addEventListener('click', (e) => {
            e.preventDefault();
            const targetTab = tab.getAttribute('data-tab');
            console.log(`Tab clicked: ${targetTab}`);
            switchTab(targetTab);
        });
    });
}

function switchTab(tabId) {
    console.log(`Attempting to switch to tab: ${tabId}`);
    // Update active class in sidebar
    document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
    const activeTab = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
    if (activeTab) {
        activeTab.classList.add('active');
        console.log(`Set ${tabId} nav item to active`);
    }
    
    // Show content
    document.querySelectorAll('.tab-content').forEach(content => {
        content.style.display = 'none';
    });
    const content = document.getElementById(`${tabId}-content`);
    if (content) {
        content.style.display = 'block';
        console.log(`Displayed ${tabId}-content`);
    } else {
        console.error(`Missing tab content: ${tabId}-content`);
    }

    if (tabId === 'candidates') fetchCandidates();
}

// --- Candidate Database ---
async function fetchCandidates() {
    const container = document.getElementById('candidates-content');
    if (!container) return;
    container.innerHTML = '<h2>Database Candidates</h2><div class="glass" style="padding: 40px; text-align: center;">Loading your analysis history...</div>';

    try {
        console.log("Fetching sessions from backend...");
        const response = await fetch(`${API_BASE}/sessions`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const data = await response.json();
        console.log("Sessions data received:", data);
        
        if (data.sessions && data.sessions.length > 0) {
            let html = '<h2>Database Candidates</h2><div class="candidate-list">';
            for (const session of data.sessions) {
                const rankRes = await fetch(`${API_BASE}/rank/${session.id}`, {
                    headers: { 'Authorization': `Bearer ${authToken}` }
                });
                if (!rankRes.ok) continue;
                const rankData = await rankRes.json();
                rankData.results.forEach(r => {
                    const candidateStr = JSON.stringify(r).replace(/"/g, '&quot;');
                    html += `
                        <div class="glass candidate-card" onclick="showFeedback(${candidateStr})">
                            <div class="avatar" style="color: var(--primary); background: rgba(99, 102, 241, 0.1); width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: bold;">
                                ${r.candidate_name ? r.candidate_name.substring(0, 2).toUpperCase() : '??'}
                            </div>
                            <div style="margin-left: 20px; flex: 1;">
                                <h4 style="font-size: 1.1rem; margin: 0;">${r.candidate_name || r.filename}</h4>
                                <p style="font-size: 0.85rem; color: var(--text-muted); margin: 0;">${session.job_title || 'General'}</p>
                            </div>
                            <div style="text-align: right; margin-right: 20px;">
                                <p style="font-size: 0.75rem; color: var(--text-muted); margin: 0;">Score</p>
                                <p style="font-weight: 600; margin: 0;">${Math.round(r.overall_score)}%</p>
                            </div>
                            <button class="btn btn-outline" style="padding: 6px 12px; font-size: 0.75rem;">View</button>
                        </div>`;
                });
            }
            html += '</div>';
            container.innerHTML = html;
        } else {
            container.innerHTML = '<h2>Database Candidates</h2><div class="glass" style="padding: 40px; text-align: center;">No history found. Start by analyzing some resumes!</div>';
        }
    } catch (err) {
        console.error("History fetch error:", err);
        container.innerHTML = `<div class="glass" style="padding: 20px; color: #ef4444;">Error: ${err.message}</div>`;
    }
}

// --- AI Feedback ---
window.showFeedback = function(candidate) {
    console.log("Showing feedback for candidate:", candidate);
    switchTab('feedback');
    const container = document.getElementById('feedback-content');
    if (!container) return;
    container.innerHTML = `
        <header class="flex justify-between align-center" style="margin-bottom: 32px;">
            <div>
                <h2 style="font-size: 1.8rem; margin-bottom: 4px;">AI Analysis: ${candidate.candidate_name || candidate.filename}</h2>
                <p style="color: var(--text-muted);">Comprehensive match assessment</p>
            </div>
            <div class="score-badge score-high" style="font-size: 1.1rem;">
                ${Math.round(candidate.overall_score)}% Match
            </div>
        </header>
        <div class="feature-grid" style="display: grid; grid-template-columns: 1fr 1fr; gap: 24px;">
            <div class="glass feature-card" style="padding: 24px;">
                <h3 style="margin-bottom: 16px;">Missing Skills</h3>
                <div class="flex gap-2" style="flex-wrap: wrap;">
                    ${candidate.missing_skills && candidate.missing_skills.length > 0 
                        ? candidate.missing_skills.map(s => `<span class="skill-tag" style="color:#ef4444; border: 1px solid rgba(239, 68, 68, 0.2); padding: 4px 10px; border-radius: 6px; font-size: 0.8rem;">${s}</span>`).join('') 
                        : '<p style="color:#10b981;">No gaps found!</p>'}
                </div>
            </div>
            <div class="glass feature-card" style="padding: 24px;">
                <h3 style="margin-bottom: 16px;">Improvement Tips</h3>
                <ul style="padding-left: 20px; color: var(--text-muted); font-size: 0.9rem; line-height: 1.6;">
                    ${candidate.suggestions ? candidate.suggestions.map(s => `<li style="margin-bottom: 8px;">${s}</li>`).join('') : '<li>No specific tips.</li>'}
                </ul>
            </div>
        </div>`;
};

// --- Upload ---
function initUploadZone() {
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    if (!dropZone || !fileInput) return;

    console.log("Initializing upload zone listeners");
    dropZone.addEventListener('click', () => {
        console.log("Drop zone clicked, triggering file input");
        fileInput.click();
    });

    fileInput.addEventListener('change', (e) => {
        console.log(`Files selected via input: ${e.target.files.length}`);
        handleUpload(e.target.files);
    });

    ['dragover', 'drop'].forEach(ev => {
        dropZone.addEventListener(ev, e => {
            e.preventDefault();
            if (ev === 'drop') {
                console.log(`Files dropped: ${e.dataTransfer.files.length}`);
                handleUpload(e.dataTransfer.files);
            }
        });
    });
}

async function handleUpload(files) {
    if (files.length === 0) return;
    const jd = document.getElementById('jd-input').value.trim();
    if (!jd) {
        console.warn("Upload attempt without Job Description");
        return alert("Please paste the Job Description first!");
    }

    console.log(`Starting upload and analysis for ${files.length} files...`);
    const btn = document.getElementById('analyze-btn');
    const originalText = btn.innerText;
    btn.innerText = "Analyzing...";
    btn.disabled = true;

    const formData = new FormData();
    formData.append('job_description', jd);
    formData.append('job_title', jd.substring(0, 50));
    for (let f of files) formData.append('files[]', f);

    try {
        const upRes = await fetch(`${API_BASE}/upload-resume`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${authToken}` },
            body: formData
        });
        const upData = await upRes.json();
        if (!upRes.ok) throw new Error(upData.error || "Upload failed");
        
        currentSessionId = upData.session_id;
        localStorage.setItem('currentSessionId', currentSessionId);
        console.log("Files uploaded, session created:", currentSessionId);

        const anRes = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${authToken}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: currentSessionId })
        });
        const anData = await anRes.json();
        if (!anRes.ok) throw new Error(anData.error || "Analysis failed");
        
        console.log("Analysis complete, rendering results");
        renderResults(anData.results);
    } catch (err) {
        console.error("Upload/Analysis process failed:", err);
        alert(`Process Failed: ${err.message}`);
    } finally {
        btn.innerText = originalText;
        btn.disabled = false;
    }
}

function renderResults(results) {
    const list = document.getElementById('candidate-list');
    if (!list) return;

    list.innerHTML = results.map(r => `
        <div class="glass candidate-card" onclick="showFeedback(${JSON.stringify(r).replace(/"/g, '&quot;')})">
            <div style="flex:1;">
                <h4 style="margin:0;">${r.candidate_name || r.filename}</h4>
                <p style="font-size: 0.8rem; color: var(--text-muted); margin-top: 4px;">Rank #${r.rank}</p>
            </div>
            <div class="score-badge ${r.overall_score >= 70 ? 'score-high' : 'score-mid'}">
                ${Math.round(r.overall_score)}% Match
            </div>
        </div>`).join('');
}

// --- Export ---
function initExportBtn() {
    const btn = document.getElementById('export-btn');
    if (!btn) {
        console.error("Export PDF button (id: export-btn) not found in DOM");
        return;
    }

    console.log("Initializing Export PDF button listener");
    btn.onclick = async function() {
        console.log("Export button clicked manually (onclick)");
        if (!currentSessionId) {
            console.warn("Export attempted without an active session");
            return alert("Please perform an analysis first!");
        }

        const originalText = btn.innerText;
        btn.innerText = "Downloading...";
        btn.disabled = true;

        try {
            console.log(`Requesting PDF report for session ${currentSessionId}...`);
            const res = await fetch(`${API_BASE}/export/${currentSessionId}`, {
                headers: { 'Authorization': `Bearer ${authToken}` }
            });
            
            if (!res.ok) {
                const errData = await res.json();
                throw new Error(errData.error || "Export failed");
            }

            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `ResumeRank_Report_Session_${currentSessionId}.pdf`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            a.remove();
            console.log("PDF download triggered successfully");
        } catch (err) {
            console.error("PDF Export error:", err);
            alert(`Export Error: ${err.message}`);
        } finally {
            btn.innerText = originalText;
            btn.disabled = false;
        }
    };
}
