const API_BASE_URL = 'http://localhost:8000';

const state = {
    currentSearchResults: [],
    lastAgenticSearch: null,
};

const elements = {
    searchInput: document.getElementById('searchInput'),
    maxResults: document.getElementById('maxResults'),
    searchMaxRounds: document.getElementById('searchMaxRounds'),
    searchFollowUps: document.getElementById('searchFollowUps'),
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

function renderPaperCard(paper, index) {
    const delay = index * 50;
    return `
        <article class="paper-card bg-white rounded-xl border border-slate-200 p-5 sm:p-6 fade-in" style="animation-delay: ${delay}ms">
            <div class="flex flex-wrap items-start justify-between gap-3 mb-3">
                <span class="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold ${getSourceBadgeClass(paper.source)}">
                    ${formatSourceName(paper.source)}
                </span>
                ${paper.metadata?.citation_count ? `
                    <span class="text-xs text-slate-500">${paper.metadata.citation_count} citations</span>
                ` : ''}
            </div>
            <h3 class="text-lg font-semibold text-slate-900 mb-2 leading-snug">${paper.title}</h3>
            <p class="text-sm text-slate-600 mb-3">
                ${paper.authors?.length ? `<span class="font-medium text-slate-700">${paper.authors.join(', ')}</span>` : ''}
                ${paper.published ? ` · ${new Date(paper.published).getFullYear()}` : ''}
            </p>
            <p class="text-sm text-slate-600 leading-relaxed mb-4">${truncate(paper.abstract)}</p>
            <div class="flex flex-wrap items-center gap-2">
                ${paper.pdf_url ? `
                    <a href="${paper.pdf_url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-indigo-600 hover:bg-indigo-50 transition">PDF</a>
                ` : ''}
                ${paper.url ? `
                    <a href="${paper.url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-slate-600 hover:bg-slate-100 transition">Source</a>
                ` : ''}
            </div>
        </article>
    `;
}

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
        <p class="text-sm text-slate-600 mb-4">${state.currentSearchResults.length} papers found</p>
        <div class="grid grid-cols-1 gap-4">${papersHtml}</div>
    `;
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
