const API_BASE_URL = 'http://localhost:8001';
const PAPERS_PER_PAGE = 5;

const state = {
    currentSearchResults: [],
    lastAgenticSearch: null,
    streaming: false,
    papersPage: 1,
    visibleSynthesis: '',
    pendingSynthesisText: '',
    typingFrameId: null,
    selectedPaperKeys: new Set(),
    collectionId: null,
    collectionMetadata: [],
    collectionSynthesis: '',
    chatHistory: [],
    collectionLoading: false,
};

const elements = {
    searchInput: document.getElementById('searchInput'),
    maxResults: document.getElementById('maxResults'),
    searchMaxRounds: document.getElementById('searchMaxRounds'),
    searchFollowUps: document.getElementById('searchFollowUps'),
    deepSearch: document.getElementById('deepSearch'),
    searchBtn: document.getElementById('searchBtn'),
    llmStatusBadge: document.getElementById('llmStatusBadge'),
    tryQueries: document.querySelectorAll('.try-query'),
    sourceCheckboxes: document.querySelectorAll('.source-checkbox'),
    searchResultsContainer: document.getElementById('searchResultsContainer'),
};

function setLoading(button, isLoading, loadingText = 'Loading...') {
    if (isLoading) {
        button.disabled = true;
        button.dataset.originalText = button.textContent.trim();
        button.textContent = loadingText;
    } else {
        button.disabled = false;
        button.textContent = button.dataset.originalText || button.textContent;
    }
}

function showLoading(container) {
    container.innerHTML = `
        <div class="space-y-4">
            <div class="h-24 bg-white rounded-xl border border-slate-200 p-6 animate-pulse">
                <div class="h-4 bg-slate-200 rounded w-3/4 mb-3"></div>
                <div class="h-3 bg-slate-200 rounded w-1/2 mb-2"></div>
                <div class="h-3 bg-slate-200 rounded w-full"></div>
            </div>
        </div>
    `;
}

function showError(container, message) {
    container.innerHTML = `
        <div class="rounded-xl bg-red-50 border border-red-200 p-6 text-center">
            <p class="text-red-700 font-medium mb-1">Something went wrong</p>
            <p class="text-sm text-red-600">${message}</p>
        </div>
    `;
}

function showEmpty(container, title, message) {
    container.innerHTML = `
        <div class="text-center py-12">
            <h3 class="text-lg font-medium text-slate-900 mb-1">${title}</h3>
            <p class="text-slate-500">${message}</p>
        </div>
    `;
}

function formatSourceName(source) {
    const names = {
        arxiv: 'arXiv',
        semantic_scholar: 'Semantic Scholar',
        openalex: 'OpenAlex',
    };
    return names[source] || source;
}

function getSourceBadgeClass(source) {
    return `badge-${source}`;
}

function truncate(text, maxLength = 280) {
    if (!text) return '';
    if (text.length <= maxLength) return text;
    return text.substring(0, maxLength).trim() + '...';
}

function escapeHtml(text) {
    return String(text || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function getPaperKey(paper) {
    return `${paper.source || 'unknown'}::${paper.title || 'untitled'}`;
}

function getTotalPaperPages() {
    return Math.max(1, Math.ceil(state.currentSearchResults.length / PAPERS_PER_PAGE));
}

function getPaginatedPapers() {
    const totalPages = getTotalPaperPages();
    if (state.papersPage > totalPages) {
        state.papersPage = totalPages;
    }
    const start = (state.papersPage - 1) * PAPERS_PER_PAGE;
    return state.currentSearchResults.slice(start, start + PAPERS_PER_PAGE);
}

function stopTypingAnimation() {
    if (state.typingFrameId) {
        cancelAnimationFrame(state.typingFrameId);
        state.typingFrameId = null;
    }
}

function syncSynthesisText() {
    const synthesisText = document.getElementById('synthesisText');
    if (synthesisText) {
        synthesisText.textContent = state.visibleSynthesis;
    }
}

function stepTypingAnimation() {
    if (!state.pendingSynthesisText.length) {
        state.typingFrameId = null;
        return;
    }

    const charsPerFrame = 1;
    state.visibleSynthesis += state.pendingSynthesisText.slice(0, charsPerFrame);
    state.pendingSynthesisText = state.pendingSynthesisText.slice(charsPerFrame);
    syncSynthesisText();

    state.typingFrameId = requestAnimationFrame(stepTypingAnimation);
}

function queueSynthesisText(text) {
    if (!text) return;
    state.pendingSynthesisText += text;
    if (!state.typingFrameId) {
        state.typingFrameId = requestAnimationFrame(stepTypingAnimation);
    }
}

function renderPaperCard(paper, index) {
    const delay = index * 50;
    const key = getPaperKey(paper);
    const checked = state.selectedPaperKeys.has(key) ? 'checked' : '';
    return `
        <article class="paper-card bg-white rounded-xl border border-slate-200 p-5 sm:p-6 fade-in" data-paper-key="${escapeHtml(key)}" style="animation-delay: ${delay}ms">
            <div class="flex items-start gap-3 mb-3">
                <input type="checkbox" class="paper-select mt-1 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500" data-paper-key="${escapeHtml(key)}" ${checked}>
                <div class="flex-1">
            <div class="flex flex-wrap items-start justify-between gap-3 mb-3">
                <span class="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold ${getSourceBadgeClass(paper.source)}">
                    ${formatSourceName(paper.source)}
                </span>
                ${paper.metadata?.citation_count ? `
                    <span class="text-xs text-slate-500">${paper.metadata.citation_count} citations</span>
                ` : ''}
            </div>
            <h3 class="text-lg font-semibold text-slate-900 mb-2 leading-snug">${escapeHtml(paper.title)}</h3>
            <p class="text-sm text-slate-600 mb-3">
                ${paper.authors?.length ? `<span class="font-medium text-slate-700">${escapeHtml(paper.authors.join(', '))}</span>` : ''}
                ${paper.published ? ` · ${new Date(paper.published).getFullYear()}` : ''}
            </p>
            <p class="text-sm text-slate-600 leading-relaxed mb-4">${escapeHtml(truncate(paper.abstract))}</p>
            <div class="flex flex-wrap items-center gap-2">
                ${paper.pdf_url ? `
                    <a href="${paper.pdf_url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-indigo-600 hover:bg-indigo-50 transition">PDF</a>
                ` : ''}
                ${paper.url ? `
                    <a href="${paper.url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-slate-600 hover:bg-slate-100 transition">Source</a>
                ` : ''}
            </div>
                </div>
            </div>
        </article>
    `;
}

function initStreamingSearchState(query) {
    stopTypingAnimation();
    state.streaming = true;
    state.currentSearchResults = [];
    state.papersPage = 1;
    state.visibleSynthesis = '';
    state.pendingSynthesisText = '';
    state.selectedPaperKeys = new Set();
    state.lastAgenticSearch = {
        query,
        planned_queries: [],
        total_papers: 0,
        search_log: [],
        follow_up_queries: [],
        papers: [],
        synthesis: '',
        statusMessage: 'Starting agent…',
    };
    renderSearchResults();
}

function applyStreamEvent(event) {
    const data = state.lastAgenticSearch;
    if (!data) return;

    switch (event.type) {
        case 'status':
            data.statusMessage = event.message;
            break;
        case 'planned_queries':
            data.planned_queries = event.queries || [];
            break;
        case 'follow_up_queries':
            data.follow_up_queries = [...data.follow_up_queries, ...(event.queries || [])];
            break;
        case 'search':
            data.search_log.push({
                round: event.round,
                query: event.query,
                papers_found: event.papers_found,
                planned: event.planned,
            });
            break;
        case 'paper':
            if (event.paper) {
                const exists = state.currentSearchResults.some(
                    p => p.title === event.paper.title && p.source === event.paper.source
                );
                if (!exists) {
                    state.currentSearchResults.push(event.paper);
                    data.papers = state.currentSearchResults;
                    data.total_papers = state.currentSearchResults.length;
                }
            }
            break;
        case 'synthesis_chunk':
            data.synthesis = (data.synthesis || '') + (event.chunk || '');
            queueSynthesisText(event.chunk || '');
            break;
        case 'result':
            const output = event.output || {};
            state.lastAgenticSearch = {
                ...output,
                statusMessage: null,
            };
            state.currentSearchResults = output.papers || [];
            {
                const finalSynthesis = output.synthesis || '';
                const alreadyScheduled = state.visibleSynthesis + state.pendingSynthesisText;
                if (finalSynthesis.startsWith(alreadyScheduled)) {
                    queueSynthesisText(finalSynthesis.slice(alreadyScheduled.length));
                } else {
                    stopTypingAnimation();
                    state.visibleSynthesis = '';
                    state.pendingSynthesisText = '';
                    queueSynthesisText(finalSynthesis);
                }
            }
            break;
        default:
            break;
    }
    renderSearchResults();
}

async function consumeAgentStream(response) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';

        for (const part of parts) {
            const line = part.split('\n').find(l => l.startsWith('data: '));
            if (!line) continue;
            try {
                applyStreamEvent(JSON.parse(line.slice(6)));
            } catch (err) {
                console.warn('Failed to parse stream event:', err);
            }
        }
    }

    if (buffer.trim()) {
        const line = buffer.split('\n').find(l => l.startsWith('data: '));
        if (line) {
            try {
                applyStreamEvent(JSON.parse(line.slice(6)));
            } catch (err) {
                console.warn('Failed to parse final stream event:', err);
            }
        }
    }
}

async function searchPapers() {
    const query = elements.searchInput.value.trim();
    if (!query) return;

    const maxResults = parseInt(elements.maxResults.value, 10) || 10;
    const maxRounds = parseInt(elements.searchMaxRounds?.value, 10) || 2;
    const followUps = parseInt(elements.searchFollowUps?.value, 10);
    const deepSearch = Boolean(elements.deepSearch?.checked);
    const selectedSources = Array.from(elements.sourceCheckboxes)
        .filter(cb => cb.checked)
        .map(cb => cb.value);

    setLoading(elements.searchBtn, true, 'Agent thinking…');
    initStreamingSearchState(query);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/agents/research/iterative/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                query,
                max_rounds: maxRounds,
                follow_up_queries: Number.isFinite(followUps) ? followUps : 2,
                max_results_per_query: maxResults,
                initial_queries: 3,
                deep_search: deepSearch,
                sources: selectedSources,
            }),
        });

        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        await consumeAgentStream(response);
    } catch (err) {
        state.streaming = false;
        showError(
            elements.searchResultsContainer,
            err.message || 'Agentic search failed. Is the backend running with Ollama?'
        );
    } finally {
        state.streaming = false;
        setLoading(elements.searchBtn, false);
    }
}

function renderSearchResults() {
    const data = state.lastAgenticSearch;
    if (!data) {
        showEmpty(
            elements.searchResultsContainer,
            'Ask a research question',
            'The agent will plan search queries, search paper sources, and synthesize results.'
        );
        return;
    }

    if (!document.getElementById('agentSynthesisCard')) {
        elements.searchResultsContainer.innerHTML = `
            <div id="agentSynthesisCard" class="bg-white rounded-xl border border-slate-200 p-6 mb-4 fade-in">
                <h3 class="text-lg font-semibold text-slate-900 mb-1">Agent synthesis</h3>
                <p id="agentSummaryLine" class="text-sm text-slate-600 mb-4"></p>
                <div id="agentStatus" class="mb-4"></div>
                <div id="plannedQueriesSection" class="mb-4 hidden">
                    <p class="text-sm font-medium text-slate-700 mb-1">Planned queries</p>
                    <div id="plannedQueriesList" class="flex flex-wrap gap-2"></div>
                </div>
                <div id="searchLogSection" class="mb-4 hidden">
                    <p class="text-sm font-medium text-slate-700 mb-1">Search log</p>
                    <ul id="searchLogList" class="text-sm text-slate-600 space-y-1"></ul>
                </div>
                <div id="followUpQueriesSection" class="mb-4 hidden">
                    <p class="text-sm font-medium text-slate-700 mb-1">Follow-up queries</p>
                    <div id="followUpQueriesList" class="flex flex-wrap gap-2"></div>
                </div>
                <div id="synthesisText" class="synthesis-text text-slate-700 whitespace-pre-wrap"></div>
            </div>
            <p id="papersCount" class="text-sm text-slate-600 mb-2"></p>
            <div id="selectionBar" class="hidden flex flex-wrap items-center gap-3 mb-4 p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span id="selectedCount" class="text-sm text-slate-700">0 selected</span>
                <button id="selectAllPapersBtn" type="button" class="text-sm text-indigo-600 hover:text-indigo-700">Select all</button>
                <button id="analyzeSelectedBtn" type="button" class="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium">Analyze selected</button>
            </div>
            <div id="papersGrid" class="grid grid-cols-1 gap-4"></div>
            <div id="papersPagination"></div>
        `;
    }

    const summaryLine = document.getElementById('agentSummaryLine');
    const status = document.getElementById('agentStatus');
    const plannedSection = document.getElementById('plannedQueriesSection');
    const plannedList = document.getElementById('plannedQueriesList');
    const searchLogSection = document.getElementById('searchLogSection');
    const searchLogList = document.getElementById('searchLogList');
    const followUpSection = document.getElementById('followUpQueriesSection');
    const followUpList = document.getElementById('followUpQueriesList');
    const synthesisText = document.getElementById('synthesisText');
    const papersCount = document.getElementById('papersCount');

    summaryLine.textContent = `${data.total_papers || 0} unique papers · ${elements.searchInput.value.trim()}`;
    const totalPapers = state.currentSearchResults.length;
    const totalPages = getTotalPaperPages();
    if (totalPages > 1) {
        const start = (state.papersPage - 1) * PAPERS_PER_PAGE + 1;
        const end = Math.min(state.papersPage * PAPERS_PER_PAGE, totalPapers);
        papersCount.textContent = `${totalPapers} papers found · showing ${start}–${end}`;
    } else {
        papersCount.textContent = `${totalPapers} papers found`;
    }

    const selectionBar = document.getElementById('selectionBar');
    const selectedCount = document.getElementById('selectedCount');
    if (selectionBar && selectedCount) {
        const hasPapers = state.currentSearchResults.length > 0 && !state.streaming;
        selectionBar.classList.toggle('hidden', !hasPapers);
        selectedCount.textContent = `${state.selectedPaperKeys.size} selected`;
    }

    if (data.statusMessage) {
        status.className = 'mb-4 flex items-center gap-2 text-sm text-indigo-700';
        status.innerHTML = `
            ${state.streaming ? '<span class="inline-block w-2 h-2 rounded-full bg-indigo-500 animate-pulse"></span>' : ''}
            <span>${escapeHtml(data.statusMessage)}</span>
        `;
    } else {
        status.className = 'hidden';
        status.innerHTML = '';
    }

    const plannedQueries = data.planned_queries || [];
    plannedSection.classList.toggle('hidden', plannedQueries.length === 0);
    plannedList.innerHTML = plannedQueries.map(q => `
        <span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${escapeHtml(q)}</span>
    `).join('');

    const searchLog = data.search_log || [];
    searchLogSection.classList.toggle('hidden', searchLog.length === 0);
    searchLogList.innerHTML = searchLog.map(log => `
        <li>Round ${log.round}: "${escapeHtml(log.query)}" → ${log.papers_found} papers</li>
    `).join('');

    const followUpQueries = data.follow_up_queries || [];
    followUpSection.classList.toggle('hidden', followUpQueries.length === 0);
    followUpList.innerHTML = followUpQueries.map(q => `
        <span class="px-2 py-1 rounded-md bg-slate-100 text-slate-700 text-xs">${escapeHtml(q)}</span>
    `).join('');

    synthesisText.textContent = state.visibleSynthesis || '';

    renderPapersGrid();
}

function renderPaginationControls() {
    const totalPages = getTotalPaperPages();
    if (totalPages <= 1) {
        return '';
    }

    const pageButtons = [];
    for (let page = 1; page <= totalPages; page += 1) {
        const isActive = page === state.papersPage;
        pageButtons.push(`
            <button
                type="button"
                data-page="${page}"
                class="pagination-btn px-3 py-1.5 rounded-lg text-sm font-medium transition ${isActive ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'}"
                ${isActive ? 'aria-current="page"' : ''}
            >${page}</button>
        `);
    }

    return `
        <nav id="papersPaginationNav" class="flex flex-wrap items-center justify-center gap-2 mt-6" aria-label="Papers pagination">
            <button
                type="button"
                id="prevPageBtn"
                class="px-3 py-1.5 rounded-lg text-sm font-medium bg-slate-100 text-slate-700 hover:bg-slate-200 transition disabled:opacity-50 disabled:cursor-not-allowed"
                ${state.papersPage <= 1 ? 'disabled' : ''}
            >Previous</button>
            ${pageButtons.join('')}
            <button
                type="button"
                id="nextPageBtn"
                class="px-3 py-1.5 rounded-lg text-sm font-medium bg-slate-100 text-slate-700 hover:bg-slate-200 transition disabled:opacity-50 disabled:cursor-not-allowed"
                ${state.papersPage >= totalPages ? 'disabled' : ''}
            >Next</button>
        </nav>
    `;
}

function renderPapersGrid() {
    const papersGrid = document.getElementById('papersGrid');
    const paginationContainer = document.getElementById('papersPagination');
    if (!papersGrid || !paginationContainer) return;

    const pagePapers = getPaginatedPapers();
    papersGrid.innerHTML = pagePapers.map((paper, index) => renderPaperCard(paper, index)).join('');
    papersGrid.querySelectorAll('.paper-select').forEach(checkbox => {
        checkbox.addEventListener('change', onPaperSelectChange);
    });

    paginationContainer.innerHTML = renderPaginationControls();
}

function onPaperSelectChange(event) {
    const key = event.target.dataset.paperKey;
    if (event.target.checked) {
        state.selectedPaperKeys.add(key);
    } else {
        state.selectedPaperKeys.delete(key);
    }
    const selectedCount = document.getElementById('selectedCount');
    if (selectedCount) {
        selectedCount.textContent = `${state.selectedPaperKeys.size} selected`;
    }
}

function getSelectedPapers() {
    return state.currentSearchResults.filter(paper => state.selectedPaperKeys.has(getPaperKey(paper)));
}

async function consumeSimpleStream(response, onChunk) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const part of parts) {
            const line = part.split('\n').find(l => l.startsWith('data: '));
            if (!line) continue;
            try {
                const event = JSON.parse(line.slice(6));
                if (event.type === 'chunk') onChunk(event.chunk || '');
            } catch (err) {
                console.warn('Stream parse error:', err);
            }
        }
    }
}

function renderCollectionPanel() {
    const panel = document.getElementById('collectionPanel');
    if (!panel) return;
    panel.classList.remove('hidden');

    const metadataList = document.getElementById('collectionMetadata');
    const synthesisEl = document.getElementById('collectionSynthesis');
    const chatLog = document.getElementById('chatLog');

    if (metadataList) {
        metadataList.innerHTML = state.collectionMetadata.map(record => `
            <tr class="border-t border-slate-100">
                <td class="py-2 pr-4 text-sm text-slate-900">${escapeHtml(record.title)}</td>
                <td class="py-2 pr-4 text-sm text-slate-600">${escapeHtml((record.authors || []).join(', '))}</td>
                <td class="py-2 pr-4 text-sm text-slate-600">${escapeHtml(record.year || '')}</td>
                <td class="py-2 text-sm text-slate-600">${record.citation_count ?? ''}</td>
            </tr>
        `).join('');
    }

    if (synthesisEl) {
        synthesisEl.textContent = state.collectionSynthesis || '';
    }

    if (chatLog) {
        chatLog.innerHTML = state.chatHistory.map(msg => `
            <div class="mb-3 ${msg.role === 'user' ? 'text-right' : 'text-left'}">
                <span class="inline-block px-3 py-2 rounded-xl text-sm ${msg.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-800'}">
                    ${escapeHtml(msg.content)}
                </span>
            </div>
        `).join('');
        chatLog.scrollTop = chatLog.scrollHeight;
    }
}

async function analyzeSelectedPapers() {
    const papers = getSelectedPapers();
    if (!papers.length) {
        alert('Select at least one paper.');
        return;
    }

    const btn = document.getElementById('analyzeSelectedBtn');
    setLoading(btn, true, 'Analyzing…');
    state.collectionLoading = true;
    state.collectionSynthesis = '';
    state.chatHistory = [];

    try {
        const createRes = await fetch(`${API_BASE_URL}/api/v1/collections`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ papers }),
        });
        if (!createRes.ok) throw new Error(`HTTP ${createRes.status}`);
        const created = await createRes.json();
        state.collectionId = created.collection_id;

        const metaRes = await fetch(`${API_BASE_URL}/api/v1/collections/${state.collectionId}/metadata`);
        if (!metaRes.ok) throw new Error(`HTTP ${metaRes.status}`);
        const meta = await metaRes.json();
        state.collectionMetadata = meta.records || [];
        renderCollectionPanel();

        const synthRes = await fetch(`${API_BASE_URL}/api/v1/collections/${state.collectionId}/synthesize/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ focus: '', stream: true }),
        });
        if (!synthRes.ok) throw new Error(`HTTP ${synthRes.status}`);

        const synthesisEl = document.getElementById('collectionSynthesis');
        await consumeSimpleStream(synthRes, chunk => {
            state.collectionSynthesis += chunk;
            if (synthesisEl) synthesisEl.textContent = state.collectionSynthesis;
        });
    } catch (err) {
        alert(err.message || 'Failed to analyze selected papers.');
    } finally {
        state.collectionLoading = false;
        setLoading(btn, false);
    }
}

async function sendCollectionChat() {
    const input = document.getElementById('chatInput');
    const message = input?.value.trim();
    if (!message || !state.collectionId) return;

    state.chatHistory.push({ role: 'user', content: message });
    input.value = '';
    renderCollectionPanel();

    const sendBtn = document.getElementById('chatSendBtn');
    setLoading(sendBtn, true, '…');

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${state.collectionId}/chat/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message,
                history: state.chatHistory.slice(0, -1),
                stream: true,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        let reply = '';
        state.chatHistory.push({ role: 'assistant', content: '' });
        const assistantIndex = state.chatHistory.length - 1;

        await consumeSimpleStream(response, chunk => {
            reply += chunk;
            state.chatHistory[assistantIndex].content = reply;
            renderCollectionPanel();
        });
    } catch (err) {
        state.chatHistory.push({ role: 'assistant', content: err.message || 'Chat failed.' });
        renderCollectionPanel();
    } finally {
        setLoading(sendBtn, false);
    }
}

function goToPapersPage(page) {
    const totalPages = getTotalPaperPages();
    const nextPage = Math.min(Math.max(1, page), totalPages);
    if (nextPage === state.papersPage) return;
    state.papersPage = nextPage;
    renderPapersGrid();
    const papersCount = document.getElementById('papersCount');
    if (papersCount && totalPages > 1) {
        const total = state.currentSearchResults.length;
        const start = (state.papersPage - 1) * PAPERS_PER_PAGE + 1;
        const end = Math.min(state.papersPage * PAPERS_PER_PAGE, total);
        papersCount.textContent = `${total} papers found · showing ${start}–${end}`;
    }
    document.getElementById('papersGrid')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function bindSelectionControls() {
    elements.searchResultsContainer.addEventListener('click', (event) => {
        if (event.target.id === 'selectAllPapersBtn') {
            state.currentSearchResults.forEach(paper => state.selectedPaperKeys.add(getPaperKey(paper)));
            document.querySelectorAll('.paper-select').forEach(cb => { cb.checked = true; });
            const selectedCount = document.getElementById('selectedCount');
            if (selectedCount) selectedCount.textContent = `${state.selectedPaperKeys.size} selected`;
        }
        if (event.target.id === 'analyzeSelectedBtn') {
            analyzeSelectedPapers();
        }
        if (event.target.id === 'prevPageBtn') {
            goToPapersPage(state.papersPage - 1);
        }
        if (event.target.id === 'nextPageBtn') {
            goToPapersPage(state.papersPage + 1);
        }
        if (event.target.classList.contains('pagination-btn')) {
            goToPapersPage(parseInt(event.target.dataset.page, 10));
        }
    });
    document.getElementById('chatSendBtn')?.addEventListener('click', sendCollectionChat);
    document.getElementById('chatInput')?.addEventListener('keydown', e => {
        if (e.key === 'Enter') sendCollectionChat();
    });
}

async function loadLlmStatus() {
    if (!elements.llmStatusBadge) return;
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/agents/status`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (data.llm_enabled) {
            elements.llmStatusBadge.textContent = `${data.llm_provider || 'LLM'}: ${data.llm_model || 'ready'}`;
            elements.llmStatusBadge.className = 'text-xs px-2.5 py-1 rounded-md bg-green-50 text-green-700 whitespace-nowrap';
        } else {
            elements.llmStatusBadge.textContent = 'No LLM — set OLLAMA_MODEL';
            elements.llmStatusBadge.className = 'text-xs px-2.5 py-1 rounded-md bg-amber-50 text-amber-700 whitespace-nowrap';
        }
    } catch {
        elements.llmStatusBadge.textContent = 'Backend offline';
        elements.llmStatusBadge.className = 'text-xs px-2.5 py-1 rounded-md bg-red-50 text-red-700 whitespace-nowrap';
    }
}

async function loadSources() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/discovery/sources`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        const availableSources = data.sources || [];
        const container = document.getElementById('sourceCheckboxes');
        if (!container) return;

        const defaultSelected = ['arxiv', 'openalex'];
        container.innerHTML = availableSources.map(source => `
            <label class="flex items-center gap-2 text-sm text-slate-600">
                <input type="checkbox" value="${source.name}" class="source-checkbox rounded border-slate-300 text-indigo-600 focus:ring-indigo-500" ${defaultSelected.includes(source.name) ? 'checked' : ''}>
                ${formatSourceName(source.name)}
            </label>
        `).join('');
        elements.sourceCheckboxes = container.querySelectorAll('.source-checkbox');
    } catch (err) {
        console.warn('Failed to load sources:', err);
    }
}

elements.searchBtn.addEventListener('click', searchPapers);
elements.searchInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') searchPapers(); });
elements.tryQueries.forEach(btn => {
    btn.addEventListener('click', () => {
        elements.searchInput.value = btn.textContent;
        searchPapers();
    });
});

showEmpty(
    elements.searchResultsContainer,
    'Ask a research question',
    'The agent will plan search queries, search paper sources, and synthesize results.'
);

loadSources();
loadLlmStatus();
bindSelectionControls();
