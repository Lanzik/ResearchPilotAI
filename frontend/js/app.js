const API_BASE_URL = 'http://localhost:8000';

const state = {
    libraryPapers: [],
    currentSearchResults: [],
    agentPapers: [],
    lastAgenticSearch: null,
};

const elements = {
    tabBtns: document.querySelectorAll('.tab-btn'),
    tabContents: document.querySelectorAll('.tab-content'),
    savedCount: document.getElementById('savedCount'),
    saveDocTagsBtn: document.getElementById('saveDocTagsBtn'),
    goToLibraryBtn: document.getElementById('goToLibraryBtn'),

    // Search (agentic)
    searchInput: document.getElementById('searchInput'),
    maxResults: document.getElementById('maxResults'),
    searchMaxRounds: document.getElementById('searchMaxRounds'),
    searchFollowUps: document.getElementById('searchFollowUps'),
    searchBtn: document.getElementById('searchBtn'),
    searchIcon: document.getElementById('searchIcon'),
    btnText: document.getElementById('btnText'),
    llmStatusBadge: document.getElementById('llmStatusBadge'),
    tryQueries: document.querySelectorAll('.try-query'),
    sourceCheckboxes: document.querySelectorAll('.source-checkbox'),
    searchResultsContainer: document.getElementById('searchResultsContainer'),

    // Agents
    agentQuery: document.getElementById('agentQuery'),
    agentType: document.getElementById('agentType'),
    runAgentBtn: document.getElementById('runAgentBtn'),
    maxRounds: document.getElementById('maxRounds'),
    followUpQueries: document.getElementById('followUpQueries'),
    agentResultsContainer: document.getElementById('agentResultsContainer'),

    // Rank
    rankQuery: document.getElementById('rankQuery'),
    rankPapers: document.getElementById('rankPapers'),
    rankBtn: document.getElementById('rankBtn'),
    rankResultsContainer: document.getElementById('rankResultsContainer'),

    // PDF
    pdfUrl: document.getElementById('pdfUrl'),
    parsePdfBtn: document.getElementById('parsePdfBtn'),
    pdfResultsContainer: document.getElementById('pdfResultsContainer'),

    // Vector
    vectorTitle: document.getElementById('vectorTitle'),
    vectorSource: document.getElementById('vectorSource'),
    vectorExternalId: document.getElementById('vectorExternalId'),
    vectorText: document.getElementById('vectorText'),
    vectorTopK: document.getElementById('vectorTopK'),
    vectorQuery: document.getElementById('vectorQuery'),
    indexPaperBtn: document.getElementById('indexPaperBtn'),
    searchVectorBtn: document.getElementById('searchVectorBtn'),
    vectorResultsContainer: document.getElementById('vectorResultsContainer'),

    // Library
    librarySearch: document.getElementById('librarySearch'),
    searchLibraryBtn: document.getElementById('searchLibraryBtn'),
    libraryResultsContainer: document.getElementById('libraryResultsContainer'),
};

// Tab switching
function switchTab(tabId) {
    elements.tabBtns.forEach(btn => {
        if (btn.dataset.tab === tabId) {
            btn.classList.remove('text-slate-600', 'hover:bg-slate-100');
            btn.classList.add('bg-indigo-600', 'text-white');
        } else {
            btn.classList.remove('bg-indigo-600', 'text-white');
            btn.classList.add('text-slate-600', 'hover:bg-slate-100');
        }
    });

    elements.tabContents.forEach(content => content.classList.add('hidden'));
    document.getElementById(`${tabId}Tab`).classList.remove('hidden');

    if (tabId === 'library') {
        loadLibrary();
    }
}

elements.tabBtns.forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
});

elements.goToLibraryBtn.addEventListener('click', () => switchTab('library'));

// Library management
function isInLibrary(paper) {
    return state.libraryPapers.some(p => p.paper_id === (paper.id || `${paper.source}:${paper.external_id}`));
}

async function loadLibrary() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/library/papers?limit=200`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.libraryPapers = data.papers || [];
        updateSavedCount();
        renderLibrary();
    } catch (err) {
        showError(elements.libraryResultsContainer, err.message || 'Failed to load library.');
    }
}

async function saveToLibrary(paper) {
    const payload = {
        id: paper.id,
        source: paper.source,
        external_id: paper.external_id,
        title: paper.title,
        abstract: paper.abstract || '',
        authors: paper.authors || [],
        categories: paper.categories || [],
        published: paper.published,
        url: paper.url,
        pdf_url: paper.pdf_url,
        metadata: paper.metadata || {},
    };

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/library/papers`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        await loadLibrary();
        renderSearchResults();
        renderAgentResults();
    } catch (err) {
        alert('Failed to save paper: ' + err.message);
    }
}

async function deleteFromLibrary(recordId) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/library/papers/${recordId}`, {
            method: 'DELETE',
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        await loadLibrary();
        renderSearchResults();
    } catch (err) {
        alert('Failed to delete paper: ' + err.message);
    }
}

function updateSavedCount() {
    elements.savedCount.textContent = state.libraryPapers.length;
}

async function downloadDocTags() {
    if (state.libraryPapers.length === 0) {
        alert('No papers in library. Save papers first.');
        return;
    }

    const papers = state.libraryPapers.map(p => ({
        id: p.paper_id,
        source: p.source,
        external_id: p.external_id,
        title: p.title,
        abstract: p.abstract,
        authors: p.authors,
        categories: p.categories,
        published: p.published,
        url: p.url,
        pdf_url: p.pdf_url,
        metadata: p.metadata,
    }));

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/discovery/doctags`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ papers }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        const blob = new Blob([JSON.stringify(data.papers, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `researchpilot-doctags-${Date.now()}.json`;
        a.click();
        URL.revokeObjectURL(url);
    } catch (err) {
        alert('Failed to generate DocTags: ' + err.message);
    }
}

elements.saveDocTagsBtn.addEventListener('click', downloadDocTags);

// Loading helpers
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
            <div class="h-24 bg-white rounded-xl border border-slate-200 p-6 animate-pulse">
                <div class="h-4 bg-slate-200 rounded w-2/3 mb-3"></div>
                <div class="h-3 bg-slate-200 rounded w-1/3 mb-2"></div>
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
            <div class="w-16 h-16 mx-auto mb-4 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                </svg>
            </div>
            <h3 class="text-lg font-medium text-slate-900 mb-1">${title}</h3>
            <p class="text-slate-500">${message}</p>
        </div>
    `;
}

// Formatting
function formatSourceName(source) {
    const names = {
        arxiv: 'arXiv',
        semantic_scholar: 'Semantic Scholar',
        openalex: 'OpenAlex',
        elicit: 'Elicit',
        consensus: 'Consensus',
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

// Paper card rendering
function renderPaperCard(paper, index, showActions = true) {
    const inLibrary = isInLibrary(paper);
    const delay = index * 50;
    return `
        <article class="paper-card ${inLibrary ? 'selected' : ''} bg-white rounded-xl border border-slate-200 p-5 sm:p-6 fade-in" style="animation-delay: ${delay}ms">
            <div class="flex flex-wrap items-start justify-between gap-3 mb-3">
                <span class="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold ${getSourceBadgeClass(paper.source)}">
                    ${formatSourceName(paper.source)}
                </span>
                <div class="flex items-center gap-2">
                    ${paper.metadata?.relevance_score !== undefined ? `
                        <span class="text-xs text-slate-500" title="Relevance score">
                            score: ${paper.metadata.relevance_score.toFixed(3)}
                        </span>
                    ` : ''}
                    ${paper.metadata?.citation_count ? `
                        <span class="text-xs text-slate-500 flex items-center gap-1">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 20l4-16m2 16l4-16M6 9h14M4 15h14"></path>
                            </svg>
                            ${paper.metadata.citation_count}
                        </span>
                    ` : ''}
                </div>
            </div>

            <h3 class="text-lg font-semibold text-slate-900 mb-2 leading-snug">${paper.title}</h3>

            <p class="text-sm text-slate-600 mb-3">
                ${paper.authors?.length ? `<span class="font-medium text-slate-700">${paper.authors.join(', ')}</span> · ` : ''}
                ${paper.published ? new Date(paper.published).getFullYear() : ''}
            </p>

            <p class="text-sm text-slate-600 leading-relaxed mb-4">${truncate(paper.abstract)}</p>

            ${showActions ? `
                <div class="flex flex-wrap items-center gap-2">
                    <button class="save-library-btn px-3 py-1.5 rounded-lg text-sm font-medium transition ${inLibrary ? 'bg-indigo-100 text-indigo-700 border border-indigo-300' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'}" data-paper-id="${paper.id || `${paper.source}:${paper.external_id}`}">
                        ${inLibrary ? 'Saved' : 'Save to Library'}
                    </button>
                    ${paper.pdf_url ? `
                        <a href="${paper.pdf_url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-indigo-600 hover:bg-indigo-50 transition">
                            PDF
                        </a>
                    ` : ''}
                    ${paper.url ? `
                        <a href="${paper.url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-slate-600 hover:bg-slate-100 transition">
                            Source
                        </a>
                    ` : ''}
                    ${paper.source === 'arxiv' ? `
                        <button class="fetch-arxiv-btn px-3 py-1.5 rounded-lg text-sm font-medium bg-slate-100 text-slate-700 hover:bg-slate-200 transition" data-arxiv-id="${paper.external_id}">
                            arXiv Text
                        </button>
                    ` : ''}
                </div>
            ` : ''}
        </article>
    `;
}

// Agentic search (Ollama iterative research agent)
async function searchPapers() {
    const query = elements.searchInput.value.trim();
    if (!query) return;

    const maxResults = parseInt(elements.maxResults.value, 10) || 10;
    const maxRounds = parseInt(elements.searchMaxRounds?.value, 10) || 2;
    const followUps = parseInt(elements.searchFollowUps?.value, 10);
    const selectedSources = Array.from(elements.sourceCheckboxes)
        .filter(cb => cb.checked)
        .map(cb => cb.value);

    setLoading(elements.searchBtn, true, 'Agent thinking…');
    showLoading(elements.searchResultsContainer);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/agents/research/iterative`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                query,
                max_rounds: maxRounds,
                follow_up_queries: Number.isFinite(followUps) ? followUps : 2,
                max_results_per_query: maxResults,
                initial_queries: 3,
                sources: selectedSources,
            }),
        });

        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.lastAgenticSearch = data;
        state.currentSearchResults = data.papers || [];
        renderSearchResults();
    } catch (err) {
        showError(
            elements.searchResultsContainer,
            err.message || 'Agentic search failed. Is the backend running with Ollama?'
        );
    } finally {
        setLoading(elements.searchBtn, false);
    }
}

function renderSearchResults() {
    const data = state.lastAgenticSearch;
    if (!data || (state.currentSearchResults.length === 0 && !data.synthesis)) {
        showEmpty(
            elements.searchResultsContainer,
            'Ask a research question',
            'The agent will plan search queries, search paper sources, and synthesize results.'
        );
        return;
    }

    const papersHtml = state.currentSearchResults.map((paper, i) => renderPaperCard(paper, i)).join('');
    elements.searchResultsContainer.innerHTML = `
        <div class="bg-white rounded-xl border border-slate-200 p-6 mb-4 fade-in">
            <h3 class="text-lg font-semibold text-slate-900 mb-1">Agent synthesis</h3>
            <p class="text-sm text-slate-600 mb-4">
                ${data.total_papers || 0} unique papers · ${elements.searchInput.value.trim()}
            </p>
            ${(data.planned_queries || []).length ? `
                <div class="mb-4">
                    <p class="text-sm font-medium text-slate-700 mb-1">Planned queries</p>
                    <div class="flex flex-wrap gap-2">
                        ${data.planned_queries.map(q => `
                            <span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${q}</span>
                        `).join('')}
                    </div>
                </div>
            ` : ''}
            ${(data.search_log || []).length ? `
                <div class="mb-4">
                    <p class="text-sm font-medium text-slate-700 mb-1">Search log</p>
                    <ul class="text-sm text-slate-600 space-y-1">
                        ${data.search_log.map(log => `
                            <li>Round ${log.round}: "${log.query}" → ${log.papers_found} papers</li>
                        `).join('')}
                    </ul>
                </div>
            ` : ''}
            ${(data.follow_up_queries || []).length ? `
                <div class="mb-4">
                    <p class="text-sm font-medium text-slate-700 mb-1">Follow-up queries</p>
                    <div class="flex flex-wrap gap-2">
                        ${data.follow_up_queries.map(q => `
                            <span class="px-2 py-1 rounded-md bg-slate-100 text-slate-700 text-xs">${q}</span>
                        `).join('')}
                    </div>
                </div>
            ` : ''}
            ${data.synthesis ? `<div class="synthesis-text text-slate-700">${data.synthesis}</div>` : ''}
        </div>
        <div class="mb-4">
            <p class="text-sm text-slate-600">${state.currentSearchResults.length} papers found</p>
        </div>
        <div class="grid grid-cols-1 gap-4">${papersHtml}</div>
    `;
    attachPaperActions(elements.searchResultsContainer, state.currentSearchResults);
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

async function fetchArxivContent(arxivId, button) {
    button.textContent = 'Loading...';
    button.disabled = true;
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/discovery/arxiv/${arxivId}/content`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        showModal(`arXiv:${arxivId} — ${data.word_count} words, ${data.page_count} pages`, data.text);
    } catch (err) {
        alert('Failed to fetch arXiv content: ' + err.message);
    } finally {
        button.textContent = 'arXiv Text';
        button.disabled = false;
    }
}

// Agents
async function runAgent() {
    const query = elements.agentQuery.value.trim();
    if (!query) return;

    const type = elements.agentType.value;
    let endpoint = `${API_BASE_URL}/api/v1/agents/`;
    let body = { query, max_results: 10 };

    if (type === 'research') endpoint += 'research';
    else if (type === 'synthesize') endpoint += 'synthesize';
    else if (type === 'iterative') {
        endpoint += 'research/iterative';
        body = {
            query,
            max_rounds: parseInt(elements.maxRounds.value, 10),
            follow_up_queries: parseInt(elements.followUpQueries.value, 10),
            max_results_per_query: 5,
        };
    }

    setLoading(elements.runAgentBtn, true, 'Running...');
    showLoading(elements.agentResultsContainer);

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderAgentResults(data, type);
    } catch (err) {
        showError(elements.agentResultsContainer, err.message || 'Agent run failed.');
    } finally {
        setLoading(elements.runAgentBtn, false);
    }
}

function renderAgentResults(data, type) {
    let html = '';
    let papers = [];

    if (type === 'research' || type === 'synthesize') {
        const output = data.final_output || {};
        papers = output.papers || [];
        html = `
            <div class="bg-white rounded-xl border border-slate-200 p-6 agent-result fade-in">
                <h3 class="text-lg font-semibold text-slate-900 mb-2">Result</h3>
                <p class="text-sm text-slate-600 mb-4">Query: ${data.query} · ${output.total_papers || 0} papers</p>
                ${(output.planned_queries || []).length ? `
                    <div class="mb-4">
                        <p class="text-sm font-medium text-slate-700 mb-1">Planned queries:</p>
                        <div class="flex flex-wrap gap-2">
                            ${output.planned_queries.map(q => `
                                <span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${q}</span>
                            `).join('')}
                        </div>
                    </div>
                ` : ''}
                ${output.summary ? `<div class="synthesis-text text-slate-700 mb-6">${output.summary}</div>` : ''}
                ${output.synthesis ? `<div class="synthesis-text text-slate-700 mb-6">${output.synthesis}</div>` : ''}
                <div class="grid grid-cols-1 gap-4">
                    ${papers.map((paper, i) => renderPaperCard(paper, i)).join('')}
                </div>
            </div>
        `;
    } else if (type === 'iterative') {
        // Iterative endpoint returns a flat response (not wrapped in final_output)
        const output = data.final_output || data;
        papers = output.papers || [];
        html = `
            <div class="bg-white rounded-xl border border-slate-200 p-6 agent-result fade-in">
                <h3 class="text-lg font-semibold text-slate-900 mb-2">Iterative Research</h3>
                <p class="text-sm text-slate-600 mb-4">Query: ${data.query} · ${output.total_papers || 0} unique papers</p>
                ${(output.planned_queries || []).length ? `
                    <div class="mb-4">
                        <p class="text-sm font-medium text-slate-700 mb-1">Planned queries:</p>
                        <div class="flex flex-wrap gap-2">
                            ${output.planned_queries.map(q => `
                                <span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${q}</span>
                            `).join('')}
                        </div>
                    </div>
                ` : ''}
                <div class="mb-4">
                    <p class="text-sm font-medium text-slate-700 mb-1">Search log:</p>
                    <ul class="text-sm text-slate-600 space-y-1">
                        ${(output.search_log || []).map(log => `
                            <li>Round ${log.round}: "${log.query}" → ${log.papers_found} papers</li>
                        `).join('')}
                    </ul>
                </div>
                <div class="mb-4">
                    <p class="text-sm font-medium text-slate-700 mb-1">Follow-up queries:</p>
                    <div class="flex flex-wrap gap-2">
                        ${(output.follow_up_queries || []).map(q => `
                            <span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${q}</span>
                        `).join('')}
                    </div>
                </div>
                ${output.synthesis ? `<div class="synthesis-text text-slate-700 mb-6">${output.synthesis}</div>` : ''}
                <div class="grid grid-cols-1 gap-4">
                    ${papers.map((paper, i) => renderPaperCard(paper, i)).join('')}
                </div>
            </div>
        `;
    }

    state.agentPapers = papers;
    elements.agentResultsContainer.innerHTML = html;
    attachPaperActions(elements.agentResultsContainer, papers);
}

function attachPaperActions(container, papers) {
    container.querySelectorAll('.save-library-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const paper = papers.find(p => (p.id || `${p.source}:${p.external_id}`) === btn.dataset.paperId);
            if (paper) saveToLibrary(paper);
        });
    });

    container.querySelectorAll('.fetch-arxiv-btn').forEach(btn => {
        btn.addEventListener('click', () => fetchArxivContent(btn.dataset.arxivId, btn));
    });
}

// Rank
async function rankPapers() {
    const query = elements.rankQuery.value.trim();
    const raw = elements.rankPapers.value.trim();
    if (!query || !raw) return;

    const papers = raw.split('\n').map(line => {
        const [title, abstract] = line.split('|').map(s => s.trim());
        return { title: title || '', abstract: abstract || '', authors: [], categories: [] };
    }).filter(p => p.title);

    if (papers.length === 0) return;

    setLoading(elements.rankBtn, true, 'Ranking...');
    showLoading(elements.rankResultsContainer);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/discovery/rank`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, papers }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderRankResults(data);
    } catch (err) {
        showError(elements.rankResultsContainer, err.message || 'Ranking failed.');
    } finally {
        setLoading(elements.rankBtn, false);
    }
}

function renderRankResults(data) {
    if (data.papers.length === 0) {
        showEmpty(elements.rankResultsContainer, 'No papers to rank', 'Add at least one paper title and abstract.');
        return;
    }

    const html = data.papers.map((paper, i) => `
        <div class="paper-card bg-white rounded-xl border border-slate-200 p-5 fade-in" style="animation-delay: ${i * 50}ms">
            <div class="flex items-center justify-between mb-2">
                <h3 class="text-lg font-semibold text-slate-900">${paper.title}</h3>
                <span class="px-2.5 py-1 rounded-md text-xs font-semibold bg-indigo-600 text-white">
                    score ${paper.relevance_score.toFixed(3)}
                </span>
            </div>
            <p class="text-sm text-slate-600">${paper.abstract}</p>
        </div>
    `).join('');

    elements.rankResultsContainer.innerHTML = `
        <p class="text-sm text-slate-600 mb-4">Ranked ${data.papers.length} papers by relevance to "${data.query}"</p>
        <div class="grid grid-cols-1 gap-4">${html}</div>
    `;
}

// PDF Parse
async function parsePdf() {
    const url = elements.pdfUrl.value.trim();
    if (!url) return;

    setLoading(elements.parsePdfBtn, true, 'Parsing...');
    showLoading(elements.pdfResultsContainer);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/discovery/pdf/parse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderPdfResults(data);
    } catch (err) {
        showError(elements.pdfResultsContainer, err.message || 'PDF parsing failed.');
    } finally {
        setLoading(elements.parsePdfBtn, false);
    }
}

function renderPdfResults(data) {
    elements.pdfResultsContainer.innerHTML = `
        <div class="bg-white rounded-xl border border-slate-200 p-6 fade-in">
            <div class="flex items-center justify-between mb-4">
                <h3 class="text-lg font-semibold text-slate-900">PDF Parsed</h3>
                <div class="flex gap-2">
                    <span class="px-2.5 py-1 rounded-md text-xs font-semibold bg-slate-100 text-slate-700">${data.word_count} words</span>
                    <span class="px-2.5 py-1 rounded-md text-xs font-semibold bg-slate-100 text-slate-700">${data.page_count} pages</span>
                </div>
            </div>
            <a href="${data.url}" target="_blank" rel="noopener noreferrer" class="text-sm text-indigo-600 hover:underline block mb-4 truncate">${data.url}</a>
            <div class="pdf-text-preview">${data.text}</div>
        </div>
    `;
}

// Vector
async function indexPaper() {
    const source = elements.vectorSource.value.trim() || 'manual';
    const externalId = elements.vectorExternalId.value.trim() || `${Date.now()}`;
    const title = elements.vectorTitle.value.trim();
    const text = elements.vectorText.value.trim();

    if (!title || !text) {
        alert('Please provide a title and text to index.');
        return;
    }

    setLoading(elements.indexPaperBtn, true, 'Indexing...');
    showLoading(elements.vectorResultsContainer);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/vector/index`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                paper: {
                    source,
                    external_id: externalId,
                    title,
                    abstract: '',
                    text,
                },
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        elements.vectorResultsContainer.innerHTML = `
            <div class="rounded-xl bg-green-50 border border-green-200 p-6 fade-in">
                <p class="text-green-800 font-medium">Indexed ${data.chunks_indexed} chunks for ${data.paper_id}</p>
            </div>
        `;
    } catch (err) {
        showError(elements.vectorResultsContainer, err.message || 'Indexing failed.');
    } finally {
        setLoading(elements.indexPaperBtn, false);
    }
}

async function searchVector() {
    const query = elements.vectorQuery.value.trim();
    if (!query) return;

    const topK = parseInt(elements.vectorTopK.value, 10) || 5;
    setLoading(elements.searchVectorBtn, true, 'Searching...');
    showLoading(elements.vectorResultsContainer);

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/vector/search`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, top_k: topK }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderVectorResults(data);
    } catch (err) {
        showError(elements.vectorResultsContainer, err.message || 'Vector search failed.');
    } finally {
        setLoading(elements.searchVectorBtn, false);
    }
}

function renderVectorResults(data) {
    if (data.results.length === 0) {
        showEmpty(elements.vectorResultsContainer, 'No matching chunks', 'Index a paper first, then ask a question.');
        return;
    }

    const html = data.results.map((result, i) => `
        <div class="paper-card bg-white rounded-xl border border-slate-200 p-5 fade-in" style="animation-delay: ${i * 50}ms">
            <div class="flex items-center justify-between mb-3">
                <span class="text-xs font-semibold text-slate-500">${result.metadata.paper_id || ''}</span>
                <span class="px-2.5 py-1 rounded-md text-xs font-semibold bg-indigo-600 text-white">
                    score ${result.score.toFixed(3)}
                </span>
            </div>
            <h3 class="text-sm font-medium text-slate-900 mb-1">${result.metadata.title || 'Untitled'}</h3>
            <p class="text-sm text-slate-600 leading-relaxed">${truncate(result.text, 800)}</p>
        </div>
    `).join('');

    elements.vectorResultsContainer.innerHTML = `
        <p class="text-sm text-slate-600 mb-4">${data.results.length} chunks for "${data.query}"</p>
        <div class="grid grid-cols-1 gap-4">${html}</div>
    `;
}

// Library
function renderLibrary() {
    if (state.libraryPapers.length === 0) {
        showEmpty(elements.libraryResultsContainer, 'Library is empty', 'Save papers from search or agent results to see them here.');
        return;
    }

    const html = state.libraryPapers.map((paper, i) => `
        <div class="paper-card bg-white rounded-xl border border-slate-200 p-5 fade-in" style="animation-delay: ${i * 50}ms">
            <div class="flex items-start justify-between gap-3 mb-2">
                <div>
                    <span class="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold ${getSourceBadgeClass(paper.source)} mb-2">
                        ${formatSourceName(paper.source)}
                    </span>
                    <h3 class="text-lg font-semibold text-slate-900">${paper.title}</h3>
                </div>
                <button class="delete-library-btn p-2 rounded-lg text-red-600 hover:bg-red-50 transition" data-record-id="${paper.id}" title="Delete from library">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>
                    </svg>
                </button>
            </div>
            <p class="text-sm text-slate-600 mb-2">${paper.authors?.join(', ') || ''}</p>
            <p class="text-sm text-slate-600 leading-relaxed mb-3">${truncate(paper.abstract)}</p>
            <div class="flex flex-wrap gap-2">
                ${paper.pdf_url ? `<a href="${paper.pdf_url}" target="_blank" class="text-sm text-indigo-600 hover:underline">PDF</a>` : ''}
                ${paper.url ? `<a href="${paper.url}" target="_blank" class="text-sm text-slate-600 hover:underline">Source</a>` : ''}
                <span class="text-xs text-slate-400">saved ${new Date(paper.created_at).toLocaleDateString()}</span>
            </div>
        </div>
    `).join('');

    elements.libraryResultsContainer.innerHTML = `
        <p class="text-sm text-slate-600 mb-4">${state.libraryPapers.length} papers in library</p>
        <div class="grid grid-cols-1 gap-4">${html}</div>
    `;

    elements.libraryResultsContainer.querySelectorAll('.delete-library-btn').forEach(btn => {
        btn.addEventListener('click', () => deleteFromLibrary(parseInt(btn.dataset.recordId, 10)));
    });
}

async function searchLibrary() {
    const query = elements.librarySearch.value.trim();
    if (!query) {
        await loadLibrary();
        return;
    }

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/library/papers/search?query=${encodeURIComponent(query)}&limit=100`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.libraryPapers = data.papers || [];
        renderLibrary();
    } catch (err) {
        showError(elements.libraryResultsContainer, err.message || 'Library search failed.');
    }
}

// Modal
function showModal(title, text) {
    const modal = document.createElement('div');
    modal.className = 'fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4';
    modal.innerHTML = `
        <div class="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[80vh] flex flex-col">
            <div class="flex items-center justify-between p-4 border-b border-slate-200">
                <h3 class="text-lg font-semibold text-slate-900">${title}</h3>
                <button class="modal-close p-2 rounded-lg hover:bg-slate-100 text-slate-500">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
            <div class="p-4 overflow-y-auto flex-1">
                <div class="pdf-text-preview">${text}</div>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
    modal.querySelector('.modal-close').addEventListener('click', () => modal.remove());
    modal.addEventListener('click', (e) => { if (e.target === modal) modal.remove(); });
}

// Event listeners
elements.searchBtn.addEventListener('click', searchPapers);
elements.searchInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') searchPapers(); });
elements.tryQueries.forEach(btn => {
    btn.addEventListener('click', () => {
        elements.searchInput.value = btn.textContent;
        searchPapers();
    });
});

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

elements.runAgentBtn.addEventListener('click', runAgent);
elements.agentQuery.addEventListener('keydown', (e) => { if (e.key === 'Enter') runAgent(); });

elements.rankBtn.addEventListener('click', rankPapers);
elements.rankQuery.addEventListener('keydown', (e) => { if (e.key === 'Enter') rankPapers(); });

elements.parsePdfBtn.addEventListener('click', parsePdf);
elements.pdfUrl.addEventListener('keydown', (e) => { if (e.key === 'Enter') parsePdf(); });

elements.indexPaperBtn.addEventListener('click', indexPaper);
elements.searchVectorBtn.addEventListener('click', searchVector);
elements.vectorQuery.addEventListener('keydown', (e) => { if (e.key === 'Enter') searchVector(); });

elements.searchLibraryBtn.addEventListener('click', searchLibrary);
elements.librarySearch.addEventListener('keydown', (e) => { if (e.key === 'Enter') searchLibrary(); });

// Initial state
showEmpty(elements.searchResultsContainer, 'Ask a research question', 'The agent will plan search queries, search paper sources, and synthesize results.');
showEmpty(elements.agentResultsContainer, 'Run an agent', 'Enter a research query and choose an agent type.');
showEmpty(elements.rankResultsContainer, 'Rank papers', 'Enter a query and paste paper titles/abstracts.');
showEmpty(elements.pdfResultsContainer, 'Parse a PDF', 'Enter a public PDF URL to extract text.');
showEmpty(elements.vectorResultsContainer, 'Index and search', 'Paste paper text to index, then ask a question.');
showEmpty(elements.libraryResultsContainer, 'Library is empty', 'Save papers to see them here.');

// Load library on startup
loadLibrary();

// Load sources on startup
loadSources();

// Show Ollama / LLM status
loadLlmStatus();
