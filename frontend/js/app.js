const API_BASE_URL = (window.RP_CONFIG && window.RP_CONFIG.apiBaseUrl) || 'http://localhost:8004';
const PAPERS_PER_PAGE = 5;

const state = {
    currentSearchResults: [],
    lastAgenticSearch: null,
    streaming: false,
    papersPage: 1,
    papersTitleFilter: '',
    selectedPaperKeys: new Set(),
    collectionTabs: [],
    activeCollectionTabId: null,
    nextCollectionTabNum: 1,
    authorSearchResults: [],
    selectedAuthor: null,
    authorCorpusPapers: [],
    selectedCorpusPaperIds: new Set(),
    styleBlueprint: null,
    paperBlueprint: null,
    latestDraft: null,
    referencePapers: [],
    stormSession: null,
    stormStreaming: false,
    stormActiveChatPerspectiveId: null,
    stormPreferredTab: null,
};

const elements = {
    searchInput: document.getElementById('searchInput'),
    maxResults: document.getElementById('maxResults'),
    searchMaxRounds: document.getElementById('searchMaxRounds'),
    searchFollowUps: document.getElementById('searchFollowUps'),
    deepSearch: document.getElementById('deepSearch'),
    searchBtn: document.getElementById('searchBtn'),
    llmStatusBadge: document.getElementById('llmStatusBadge'),
    llmModelSelect: document.getElementById('llmModelSelect'),
    tryQueries: document.querySelectorAll('.try-query'),
    sourceCheckboxes: document.querySelectorAll('.source-checkbox'),
    authorSearchInput: document.getElementById('authorSearchInput'),
    authorSearchBtn: document.getElementById('authorSearchBtn'),
    authorCorpusResetBtn: document.getElementById('authorCorpusResetBtn'),
    authorSearchResults: document.getElementById('authorSearchResults'),
    authorCorpusResults: document.getElementById('authorCorpusResults'),
    blueprintAuthorInput: document.getElementById('blueprintAuthorInput'),
    blueprintBtn: document.getElementById('blueprintBtn'),
    blueprintCorpusSummary: document.getElementById('blueprintCorpusSummary'),
    styleBlueprintSection: document.getElementById('styleBlueprintSection'),
    referenceSetSummary: document.getElementById('referenceSetSummary'),
    addSearchRefsBtn: document.getElementById('addSearchRefsBtn'),
    addCorpusRefsBtn: document.getElementById('addCorpusRefsBtn'),
    clearRefsBtn: document.getElementById('clearRefsBtn'),
    blueprintOutput: document.getElementById('blueprintOutput'),
    paperTopicInput: document.getElementById('paperTopicInput'),
    paperVenueInput: document.getElementById('paperVenueInput'),
    paperClaimsInput: document.getElementById('paperClaimsInput'),
    paperBlueprintBtn: document.getElementById('paperBlueprintBtn'),
    paperBlueprintOutput: document.getElementById('paperBlueprintOutput'),
    draftStudio: document.getElementById('draftStudio'),
    draftSectionSelect: document.getElementById('draftSectionSelect'),
    draftSectionBrief: document.getElementById('draftSectionBrief'),
    draftSectionBtn: document.getElementById('draftSectionBtn'),
    reviseSectionBtn: document.getElementById('reviseSectionBtn'),
    draftEditor: document.getElementById('draftEditor'),
    draftFeedbackInput: document.getElementById('draftFeedbackInput'),
    draftCitationsSummary: document.getElementById('draftCitationsSummary'),
    draftReferencesPanel: document.getElementById('draftReferencesPanel'),
    sidebarNavButtons: document.querySelectorAll('.sidebar-nav-btn'),
    sidebarAsideCheckboxes: document.querySelectorAll('.sidebar-aside-cb'),
    sidebarCollectionCheckboxes: document.querySelectorAll('.sidebar-collection-cb'),
    workspaceShell: document.getElementById('workspaceShell'),
    sidebarCollapseBtn: document.getElementById('sidebarCollapseBtn'),
    rightSidebarCollapseBtn: document.getElementById('rightSidebarCollapseBtn'),
    paperSearchLayout: document.querySelector('.paper-search-layout'),
    workspacePanels: document.querySelectorAll('.workspace-panel'),
    searchProgressContainer: document.getElementById('searchProgressContainer'),
    papersListContainer: document.getElementById('papersListContainer'),
    collectionWorkspace: document.getElementById('collectionWorkspace'),
    collectionsEmpty: document.getElementById('collectionsEmpty'),
    collectionTabsBar: document.getElementById('collectionTabsBar'),
    collectionTabContent: document.getElementById('collectionTabContent'),
    selectionDock: document.getElementById('selectionDock'),
    dockSelectedCount: document.getElementById('dockSelectedCount'),
    stormTopicInput: document.getElementById('stormTopicInput'),
    stormMaxPerspectives: document.getElementById('stormMaxPerspectives'),
    stormMaxTurns: document.getElementById('stormMaxTurns'),
    stormMaxPapers: document.getElementById('stormMaxPapers'),
    stormRetrievePapers: document.getElementById('stormRetrievePapers'),
    stormRunBtn: document.getElementById('stormRunBtn'),
    stormPerspectivesOnlyBtn: document.getElementById('stormPerspectivesOnlyBtn'),
    stormProgress: document.getElementById('stormProgress'),
    stormOutput: document.getElementById('stormOutput'),
    stormLlmBadge: document.getElementById('stormLlmBadge'),
};

function setLoading(button, isLoading, loadingText = 'Loading...') {
    if (!button) return;
    if (isLoading) {
        button.disabled = true;
        button.dataset.originalText = button.textContent.trim();
        button.textContent = loadingText;
    } else {
        button.disabled = false;
        button.textContent = button.dataset.originalText || button.textContent;
    }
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

function downloadPaperPdf(pdfUrl, title) {
    if (!pdfUrl) return;
    const url = new URL(`${API_BASE_URL}/api/v1/paper-sections/download`);
    url.searchParams.set('url', pdfUrl);
    if (title) url.searchParams.set('filename', title);
    const a = document.createElement('a');
    a.href = url.toString();
    a.rel = 'noopener';
    document.body.appendChild(a);
    a.click();
    a.remove();
}

function getFilteredPapers() {
    const query = (state.papersTitleFilter || '').trim().toLowerCase();
    if (!query) return state.currentSearchResults;
    return state.currentSearchResults.filter((paper) =>
        String(paper.title || '').toLowerCase().includes(query)
    );
}

function getTotalPaperPages() {
    return Math.max(1, Math.ceil(getFilteredPapers().length / PAPERS_PER_PAGE));
}

function getPaginatedPapers() {
    const filtered = getFilteredPapers();
    const totalPages = Math.max(1, Math.ceil(filtered.length / PAPERS_PER_PAGE));
    if (state.papersPage > totalPages) {
        state.papersPage = totalPages;
    }
    const start = (state.papersPage - 1) * PAPERS_PER_PAGE;
    return filtered.slice(start, start + PAPERS_PER_PAGE);
}

function updatePapersCountLabel() {
    const papersCount = document.getElementById('papersCount');
    if (!papersCount) return;

    const totalAll = state.currentSearchResults.length;
    const filtered = getFilteredPapers();
    const totalFiltered = filtered.length;
    const totalPages = getTotalPaperPages();
    const filterActive = Boolean((state.papersTitleFilter || '').trim());

    if (!totalAll) {
        papersCount.textContent = '';
        return;
    }

    const scope = filterActive
        ? `${totalFiltered} matching of ${totalAll} papers`
        : `${totalAll} papers found`;

    if (totalPages > 1 && totalFiltered > 0) {
        const start = (state.papersPage - 1) * PAPERS_PER_PAGE + 1;
        const end = Math.min(state.papersPage * PAPERS_PER_PAGE, totalFiltered);
        papersCount.textContent = `${scope} · showing ${start}–${end}`;
    } else if (filterActive && totalFiltered === 0) {
        papersCount.textContent = `0 matching of ${totalAll} papers`;
    } else {
        papersCount.textContent = scope;
    }
}

function getCollectionTab(tabId) {
    return state.collectionTabs.find(tab => tab.tabId === tabId);
}

function renderPaperCard(paper, index) {
    const delay = index * 50;
    const key = getPaperKey(paper);
    const checked = state.selectedPaperKeys.has(key) ? 'checked' : '';
    const authorButtons = (paper.authors || []).slice(0, 6).map(author => `
        <button
            type="button"
            class="author-papers-btn px-2 py-1 rounded-md text-xs bg-slate-100 text-slate-700 hover:bg-slate-200 transition"
            data-author-name="${escapeHtml(author)}"
            title="Fetch all papers by ${escapeHtml(author)}"
        >${escapeHtml(author)}</button>
    `).join('');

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
            ${authorButtons ? `
                <div class="mb-3">
                    <p class="text-xs text-slate-500 mb-1">Fetch this author’s papers:</p>
                    <div class="flex flex-wrap gap-1.5">${authorButtons}</div>
                </div>
            ` : ''}
            <p class="text-sm text-slate-600 leading-relaxed mb-4">${escapeHtml(truncate(paper.abstract))}</p>
            <div class="flex flex-wrap items-center gap-2">
                ${paper.pdf_url ? `
                    <button
                        type="button"
                        class="download-pdf-btn px-3 py-1.5 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 transition"
                        data-pdf-url="${escapeHtml(paper.pdf_url)}"
                        data-pdf-title="${escapeHtml(paper.title || 'paper')}"
                    >Download PDF</button>
                    <a href="${paper.pdf_url}" target="_blank" rel="noopener noreferrer" class="px-3 py-1.5 rounded-lg text-sm font-medium text-indigo-600 hover:bg-indigo-50 transition">Open PDF</a>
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

function resetAuthorCorpus() {
    state.selectedAuthor = null;
    state.authorCorpusPapers = [];
    state.selectedCorpusPaperIds = new Set();
    state.authorSearchResults = [];
    state.styleBlueprint = null;

    if (elements.authorSearchInput) {
        elements.authorSearchInput.value = '';
    }
    if (elements.blueprintAuthorInput) {
        elements.blueprintAuthorInput.value = '';
    }
    if (elements.blueprintCorpusSummary) {
        elements.blueprintCorpusSummary.innerHTML = '';
    }
    if (elements.blueprintOutput) {
        elements.blueprintOutput.innerHTML = `
            <div class="p-3 border-dashed">
                <p class="text-slate-500 text-xs">Blueprint output appears here with voice profile, section plan, and writing guidelines.</p>
            </div>
        `;
    }

    renderAuthorSearchResults();
    renderAuthorCorpus();
    updateStyleBlueprintVisibility();
    syncRightSidebarIconStates();
}

async function searchAuthorPapers(authorName) {
    const author = String(authorName || '').trim();
    if (!author) return;
    if (elements.authorSearchInput) {
        elements.authorSearchInput.value = author;
    }
    if (elements.blueprintAuthorInput) {
        elements.blueprintAuthorInput.value = author;
    }

    const discoveryPanel = document.getElementById('feature-discovery');
    if (!discoveryPanel || discoveryPanel.classList.contains('hidden')) {
        showWorkspacePanel('feature-discovery');
    }
    scrollToAuthorCorpus();

    setLoading(elements.authorSearchBtn, true, 'Searching…');
    state.selectedAuthor = null;
    state.authorCorpusPapers = [];
    state.selectedCorpusPaperIds = new Set();
    state.authorSearchResults = [];
    renderAuthorSearchResults();
    renderAuthorCorpus();
    updateBlueprintCorpusSummary();
    // Do not clear topic search results or selectedPaperKeys — those stay available for citations.

    try {
        const params = new URLSearchParams({ q: author, max_results: '10' });
        const response = await fetch(`${API_BASE_URL}/api/v1/authors/search?${params.toString()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.authorSearchResults = data.authors || [];
        renderAuthorSearchResults();
    } catch (err) {
        if (elements.authorSearchResults) {
            showError(elements.authorSearchResults, err.message || 'Author search failed.');
        }
    } finally {
        setLoading(elements.authorSearchBtn, false);
    }
}

function renderAuthorSearchResults() {
    if (!elements.authorSearchResults) return;
    if (!state.authorSearchResults.length) {
        elements.authorSearchResults.innerHTML = '';
        syncRightSidebarIconStates();
        return;
    }
    elements.authorSearchResults.innerHTML = `
        <div class="p-3">
            <p class="text-xs font-medium text-slate-800 mb-2">Choose the matching author</p>
            <div class="space-y-2">
                ${state.authorSearchResults.map(author => `
                    <button
                        type="button"
                        class="author-result-btn w-full text-left rounded-lg border border-slate-200 bg-slate-50 p-2.5 hover:border-indigo-300 hover:bg-indigo-50 transition"
                        data-author-id="${escapeHtml(author.author_id)}"
                        data-author-name="${escapeHtml(author.display_name)}"
                    >
                        <p class="text-sm font-semibold text-slate-900">${escapeHtml(author.display_name)}</p>
                        <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(author.institution || 'Institution unavailable')} · ${formatSourceName(author.source)} · ${author.paper_count || 0} papers</p>
                        <span class="inline-block mt-1.5 text-xs text-indigo-600 font-medium">Load corpus</span>
                    </button>
                `).join('')}
            </div>
        </div>
    `;
    syncRightSidebarIconStates();
}

async function loadAuthorCorpus(authorId, authorName) {
    state.selectedAuthor = { author_id: authorId, display_name: authorName };
    state.selectedCorpusPaperIds = new Set();
    state.authorCorpusPapers = [];
    renderAuthorCorpus(true);
    updateBlueprintCorpusSummary();
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/authors/${encodeURIComponent(authorId)}/papers?max_results=30`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.authorCorpusPapers = data.papers || [];
        state.authorCorpusPapers.slice(0, 8).forEach(paper => state.selectedCorpusPaperIds.add(paper.paper_id));
        // Keep topic search (currentSearchResults / lastAgenticSearch) unchanged so
        // multi-author search hits remain available for the citation reference set.
    } catch (err) {
        if (elements.authorCorpusResults) {
            showError(elements.authorCorpusResults, err.message || 'Failed to load author corpus.');
        }
        return;
    }
    renderAuthorCorpus();
    updateBlueprintCorpusSummary();
    scrollToAuthorCorpus();
}

function renderAuthorCorpus(isLoading = false) {
    if (!elements.authorCorpusResults) return;
    if (isLoading) {
        elements.authorCorpusResults.innerHTML = '<p class="text-sm text-indigo-600">Loading author corpus…</p>';
        syncRightSidebarIconStates();
        return;
    }
    if (!state.selectedAuthor || !state.authorCorpusPapers.length) {
        elements.authorCorpusResults.innerHTML = '';
        syncRightSidebarIconStates();
        return;
    }
    elements.authorCorpusResults.innerHTML = `
        <div class="p-3">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div class="min-w-0">
                    <p class="text-sm font-semibold text-slate-900 truncate">${escapeHtml(state.selectedAuthor.display_name)}</p>
                    <p class="text-xs text-slate-500">${state.authorCorpusPapers.length} papers · select for style</p>
                </div>
                <button type="button" id="selectTopCorpusBtn" class="text-xs text-indigo-600 hover:text-indigo-700 whitespace-nowrap">Select top 8</button>
            </div>
            <div class="space-y-2 max-h-[22rem] overflow-y-auto pr-0.5">
                ${state.authorCorpusPapers.map(paper => `
                    <div class="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                        <input
                            type="checkbox"
                            class="corpus-paper-checkbox mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                            data-paper-id="${escapeHtml(paper.paper_id)}"
                            ${state.selectedCorpusPaperIds.has(paper.paper_id) ? 'checked' : ''}
                        >
                        <div class="min-w-0 flex-1">
                            <p class="text-xs font-medium text-slate-900 leading-snug">${escapeHtml(paper.title)}</p>
                            <p class="text-[11px] text-slate-500 mt-0.5">${paper.year || 'Unknown year'} · ${paper.citation_count || 0} citations</p>
                            ${paper.pdf_url ? `
                                <a
                                    href="${escapeHtml(paper.pdf_url)}"
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    class="inline-block mt-1.5 text-[11px] font-medium text-indigo-600 hover:text-indigo-700 hover:underline"
                                >Open PDF</a>
                            ` : ''}
                        </div>
                    </div>
                `).join('')}
            </div>
        </div>
    `;
    syncRightSidebarIconStates();
}

function updateStyleBlueprintVisibility() {
    const section = elements.styleBlueprintSection;
    if (!section) return;

    const ready = Boolean(state.selectedAuthor && state.authorCorpusPapers.length);
    const userVisible = isAsideSectionEnabled('styleBlueprintSection');
    section.classList.toggle('hidden', !(ready && userVisible));

    if (!ready) {
        if (elements.blueprintOutput) {
            elements.blueprintOutput.innerHTML = `
                <div class="p-3 border-dashed">
                    <p class="text-slate-500 text-xs">Blueprint output appears here with voice profile, section plan, and writing guidelines.</p>
                </div>
            `;
        }
        syncRightSidebarIconStates();
        return;
    }

    if (elements.blueprintAuthorInput && state.selectedAuthor?.display_name) {
        elements.blueprintAuthorInput.value = state.selectedAuthor.display_name;
    }
    syncRightSidebarIconStates();
}

function updateBlueprintCorpusSummary() {
    updateStyleBlueprintVisibility();
    if (!elements.blueprintCorpusSummary) return;
    if (!state.selectedAuthor || !state.authorCorpusPapers.length) {
        elements.blueprintCorpusSummary.innerHTML = '';
        return;
    }
    elements.blueprintCorpusSummary.innerHTML = `
        <div class="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2">
            <p class="text-xs text-slate-700">
                <span class="font-medium">${escapeHtml(state.selectedAuthor.display_name)}</span> ·
                ${state.selectedCorpusPaperIds.size} selected / ${state.authorCorpusPapers.length} loaded
            </p>
        </div>
    `;
}

function toReferencePaper(paper) {
    const paperId = paper.paper_id || paper.id || '';
    return {
        paper_id: paperId,
        title: paper.title || 'Untitled',
        authors: paper.authors || [],
        year: paper.year || null,
        url: paper.url || null,
    };
}

function mergeReferencePapers(papers = []) {
    const byId = new Map(
        state.referencePapers.map(paper => [paper.paper_id || paper.title, paper])
    );
    papers.forEach(paper => {
        const normalized = toReferencePaper(paper);
        const key = normalized.paper_id || normalized.title;
        if (!key) return;
        byId.set(key, normalized);
    });
    state.referencePapers = Array.from(byId.values());
    renderReferenceSetSummary();
    return state.referencePapers.length;
}

function addSelectedSearchToReferences() {
    const selected = getSelectedPapers();
    if (!selected.length) {
        showWorkspacePanel('feature-discovery', { scrollTarget: 'searchResultsSection' });
        return;
    }
    mergeReferencePapers(selected);
}

function addSelectedCorpusToReferences() {
    const selected = state.authorCorpusPapers.filter(paper =>
        state.selectedCorpusPaperIds.has(paper.paper_id)
    );
    if (!selected.length) {
        const authorSearchCb = document.querySelector('.sidebar-aside-cb[data-aside-target="aside-author-search"]');
        if (authorSearchCb && !authorSearchCb.checked) {
            authorSearchCb.checked = true;
            applyAsideSectionVisibility();
        }
        showWorkspacePanel('feature-discovery', { scrollTarget: 'authorCorpusSidebar' });
        return;
    }
    mergeReferencePapers(selected);
}

function clearReferenceSet() {
    state.referencePapers = [];
    renderReferenceSetSummary();
}

function removeReferencePaper(paperId) {
    state.referencePapers = state.referencePapers.filter(paper => paper.paper_id !== paperId);
    renderReferenceSetSummary();
}

function renderReferenceSetSummary(message = '') {
    if (!elements.referenceSetSummary) return;
    if (!state.referencePapers.length) {
        elements.referenceSetSummary.innerHTML = `
            <p class="text-xs text-slate-500">${escapeHtml(message || 'No citation references attached yet. Add papers from search or author corpora.')}</p>
        `;
        return;
    }
    elements.referenceSetSummary.innerHTML = `
        <div class="rounded-lg bg-indigo-50 border border-indigo-100 px-3 py-2">
            <p class="text-sm font-medium text-indigo-900 mb-1">Reference set</p>
            <p class="text-xs text-indigo-700 mb-2">${state.referencePapers.length} papers available for citation when drafting.${message ? ` ${escapeHtml(message)}` : ''}</p>
            <div class="flex flex-wrap gap-1.5">
                ${state.referencePapers.slice(0, 12).map((paper, index) => `
                    <button
                        type="button"
                        class="reference-remove-btn px-2 py-1 rounded-md bg-white border border-indigo-100 text-slate-700 text-xs hover:border-red-300 hover:text-red-700"
                        data-paper-id="${escapeHtml(paper.paper_id)}"
                        title="Remove from reference set"
                    >[${index + 1}] ${escapeHtml(truncate(paper.title, 48))} ×</button>
                `).join('')}
                ${state.referencePapers.length > 12 ? `<span class="text-xs text-indigo-700">+${state.referencePapers.length - 12} more</span>` : ''}
            </div>
        </div>
    `;
}

function renderBlueprintOutput(data) {
    const blueprint = data?.blueprint || data || {};
    const sectionList = (blueprint.section_patterns || blueprint.section_blueprint || [])
        .map(item => `<li class="text-slate-700">${escapeHtml(item)}</li>`)
        .join('');
    const keywordList = (blueprint.keywords || [])
        .map(item => `<span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-[11px]">${escapeHtml(item)}</span>`)
        .join('');

    elements.blueprintOutput.innerHTML = `
        <div class="p-3 space-y-3">
            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-0.5">Author</p>
                <p class="text-sm font-semibold text-slate-900">${escapeHtml(data.author_name || '')} · ${(data.paper_ids || []).length || data.total_papers || 0} papers</p>
            </div>

            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-0.5">Tone</p>
                <p class="text-xs text-slate-700 leading-relaxed">${escapeHtml(blueprint.tone || blueprint.voice_profile || 'No profile generated.')}</p>
            </div>

            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-0.5">Section Blueprint</p>
                <ol class="list-decimal list-inside space-y-1 text-xs text-slate-700">${sectionList || '<li class="text-slate-500">No sections generated.</li>'}</ol>
            </div>

            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-0.5">Contribution Framing</p>
                <p class="text-xs text-slate-700 leading-relaxed mb-2">${escapeHtml(blueprint.contribution_framing || 'No framing notes generated.')}</p>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-0.5">Citation Style</p>
                <p class="text-xs text-slate-700 leading-relaxed">${escapeHtml(blueprint.citation_style_notes || 'No citation notes generated.')}</p>
            </div>

            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-1">Recurring Keywords</p>
                <div class="flex flex-wrap gap-1.5">${keywordList || '<span class="text-xs text-slate-500">No keywords extracted.</span>'}</div>
            </div>
            <div>
                <p class="text-[11px] uppercase tracking-wide text-slate-500 mb-1">Sample Phrases</p>
                <div class="flex flex-wrap gap-1.5">${(blueprint.sample_phrases || []).map(item => `<span class="px-2 py-1 rounded-md bg-slate-50 border border-slate-200 text-slate-700 text-[11px]">${escapeHtml(item)}</span>`).join('') || '<span class="text-xs text-slate-500">No sample phrases extracted.</span>'}</div>
            </div>
        </div>
    `;
}

async function createAuthorBlueprint(authorName) {
    const author = String(authorName || '').trim();
    if (!author || !elements.blueprintOutput) return;

    const discoveryPanel = document.getElementById('feature-discovery');
    if (!discoveryPanel || discoveryPanel.classList.contains('hidden')) {
        showWorkspacePanel('feature-discovery');
    }
    scrollToAuthorCorpus();

    setLoading(elements.blueprintBtn, true, 'Creating…');
    elements.blueprintOutput.innerHTML = '<div class="p-3"><p class="text-sm text-indigo-600">Building author blueprint…</p></div>';

    try {
        const selectedPapers = state.authorCorpusPapers.filter(paper =>
            state.selectedCorpusPaperIds.size
                ? state.selectedCorpusPaperIds.has(paper.paper_id)
                : true
        );
        const papers = (selectedPapers.length ? selectedPapers : state.authorCorpusPapers.slice(0, 8)).map(paper => ({
            paper_id: paper.paper_id,
            title: paper.title,
            abstract: paper.abstract || '',
            authors: paper.authors || [],
            categories: paper.categories || [],
            year: paper.year || null,
            url: paper.url || null,
        }));
        const response = await fetch(`${API_BASE_URL}/api/v1/blueprints/style`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                author_id: state.selectedAuthor?.author_id || '',
                author_name: state.selectedAuthor?.display_name || author,
                papers,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.styleBlueprint = data;
        renderBlueprintOutput(data);
        scrollToAuthorCorpus();
    } catch (err) {
        elements.blueprintOutput.innerHTML = `<div class="p-3"><p class="text-sm text-red-600">${escapeHtml(err.message || 'Blueprint generation failed.')}</p></div>`;
    } finally {
        setLoading(elements.blueprintBtn, false);
    }
}

function getSelectedStyleBlueprintPayload() {
    if (!state.styleBlueprint) return {};
    return {
        id: state.styleBlueprint.blueprint_id,
        author_id: state.styleBlueprint.author_id,
        author_name: state.styleBlueprint.author_name,
        section_patterns: state.styleBlueprint.section_patterns || [],
        tone: state.styleBlueprint.tone || '',
        contribution_framing: state.styleBlueprint.contribution_framing || '',
        citation_style_notes: state.styleBlueprint.citation_style_notes || '',
        sample_phrases: state.styleBlueprint.sample_phrases || [],
        keywords: state.styleBlueprint.keywords || [],
    };
}

async function createPaperBlueprint() {
    const topic = elements.paperTopicInput?.value.trim();
    if (!topic) return;
    setLoading(elements.paperBlueprintBtn, true, 'Creating…');
    elements.paperBlueprintOutput.innerHTML = '<p class="text-sm text-indigo-600">Generating paper blueprint…</p>';
    try {
        const claims = (elements.paperClaimsInput?.value || '')
            .split('\n')
            .map(line => line.trim())
            .filter(Boolean);
        const response = await fetch(`${API_BASE_URL}/api/v1/blueprints/paper`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                style_blueprint_id: state.styleBlueprint?.blueprint_id || '',
                style_blueprint: getSelectedStyleBlueprintPayload(),
                author_name: state.styleBlueprint?.author_name || state.selectedAuthor?.display_name || '',
                topic,
                claims,
                target_venue: elements.paperVenueInput?.value.trim() || '',
                reference_papers: state.referencePapers,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        state.paperBlueprint = await response.json();
        renderPaperBlueprint();
    } catch (err) {
        elements.paperBlueprintOutput.innerHTML = `<p class="text-sm text-red-600">${escapeHtml(err.message || 'Paper blueprint generation failed.')}</p>`;
    } finally {
        setLoading(elements.paperBlueprintBtn, false);
    }
}

function renderPaperBlueprint() {
    const blueprint = state.paperBlueprint;
    if (!blueprint || !elements.paperBlueprintOutput) return;
    elements.paperBlueprintOutput.innerHTML = `
        <div class="rounded-xl border border-slate-200 p-4 bg-slate-50">
            <p class="text-sm font-semibold text-slate-900 mb-2">${escapeHtml(blueprint.topic)}</p>
            <p class="text-xs text-slate-500 mb-3">${escapeHtml(blueprint.target_venue || 'No venue specified')} · ${blueprint.sections.length} sections</p>
            <p class="text-xs text-slate-500 mb-3">${(blueprint.reference_papers || []).length} citation references attached to this draft</p>
            <div class="space-y-2">
                ${blueprint.sections.map(section => `
                    <div class="rounded-lg border border-slate-200 bg-white p-3">
                        <div class="flex items-center justify-between gap-3">
                            <p class="text-sm font-medium text-slate-900">${escapeHtml(section.name)}</p>
                            <span class="text-xs text-slate-500">${section.word_target || 0} words</span>
                        </div>
                        <p class="text-sm text-slate-600 mt-1">${escapeHtml(section.brief)}</p>
                    </div>
                `).join('')}
            </div>
        </div>
    `;

    if (elements.draftSectionSelect) {
        elements.draftSectionSelect.innerHTML = blueprint.sections.map(section => `
            <option value="${escapeHtml(section.name)}">${escapeHtml(section.name)}</option>
        `).join('');
    }
    elements.draftStudio?.classList.remove('hidden');
    updateDraftSectionDetails();
}

function updateDraftSectionDetails() {
    if (!state.paperBlueprint || !elements.draftSectionSelect || !elements.draftSectionBrief) return;
    const sectionName = elements.draftSectionSelect.value;
    const section = state.paperBlueprint.sections.find(item => item.name === sectionName);
    elements.draftSectionBrief.textContent = section
        ? `${section.brief} Target: ${section.word_target || 0} words.`
        : '';
}

async function streamSectionDraft() {
    if (!state.paperBlueprint || !elements.draftSectionSelect || !elements.draftEditor) return;
    const sectionName = elements.draftSectionSelect.value;
    setLoading(elements.draftSectionBtn, true, 'Drafting…');
    elements.draftEditor.value = '';
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/writing/draft/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                paper_blueprint_id: state.paperBlueprint.blueprint_id,
                section_name: sectionName,
                existing_text: '',
                reference_papers: getDraftReferencePool(),
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const draftResult = await consumeSimpleStream(response, chunk => {
            elements.draftEditor.value += chunk;
        });
        state.latestDraft = draftResult || {
            paper_blueprint_id: state.paperBlueprint.blueprint_id,
            section_name: sectionName,
            content: elements.draftEditor.value,
            references: [],
            metadata: null,
        };
        renderDraftReferences(state.latestDraft);
    } catch (err) {
        elements.draftEditor.value = err.message || 'Draft generation failed.';
    } finally {
        setLoading(elements.draftSectionBtn, false);
    }
}

async function reviseCurrentDraft() {
    if (!state.paperBlueprint || !elements.draftSectionSelect || !elements.draftEditor) return;
    const draftText = elements.draftEditor.value.trim();
    const feedback = elements.draftFeedbackInput?.value.trim();
    if (!draftText || !feedback) return;
    setLoading(elements.reviseSectionBtn, true, 'Revising…');
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/writing/revise`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                paper_blueprint_id: state.paperBlueprint.blueprint_id,
                section_name: elements.draftSectionSelect.value,
                draft_text: draftText,
                feedback,
                reference_papers: getDraftReferencePool(),
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        elements.draftEditor.value = data.content || '';
        state.latestDraft = data;
        renderDraftReferences(data);
    } catch (err) {
        elements.draftEditor.value = err.message || 'Revision failed.';
    } finally {
        setLoading(elements.reviseSectionBtn, false);
    }
}

function getDraftReferencePool() {
    if (state.referencePapers.length) {
        return state.referencePapers;
    }
    return state.paperBlueprint?.reference_papers || [];
}

function getCitedNumbersFromText(text) {
    return Array.from(
        new Set(
            (String(text || '').match(/\[(\d+)\]/g) || [])
                .map(item => parseInt(item.replace(/\[|\]/g, ''), 10))
                .filter(Number.isFinite)
        )
    ).sort((a, b) => a - b);
}

function resolveAllowedReferences(draft) {
    const fromMeta = draft?.metadata?.allowed_references;
    if (Array.isArray(fromMeta) && fromMeta.length) {
        return fromMeta;
    }
    const selectedIds = draft?.metadata?.selected_reference_ids || [];
    const pool = getDraftReferencePool();
    if (selectedIds.length) {
        const filtered = pool.filter(ref => selectedIds.includes(ref.paper_id));
        if (filtered.length) return filtered;
    }
    return pool;
}

function renderDraftReferences(draft) {
    const allowed = resolveAllowedReferences(draft);
    const citedNumbers = getCitedNumbersFromText(
        draft?.content || elements.draftEditor?.value || ''
    );
    const unresolvedFromMeta = draft?.metadata?.unresolved_citations || [];
    const unresolved = unresolvedFromMeta.length
        ? unresolvedFromMeta
        : citedNumbers.filter(number => number < 1 || number > allowed.length);
    const citedSet = new Set(citedNumbers.filter(number => number >= 1 && number <= allowed.length));

    if (elements.draftCitationsSummary) {
        const selectedCount = draft?.metadata?.selected_reference_count ?? allowed.length;
        const totalCount = draft?.metadata?.total_reference_count;
        const poolLine = selectedCount
            ? `Using ${selectedCount} section-relevant references${totalCount ? ` from a corpus of ${totalCount}` : ''}. `
            : '';
        if (!allowed.length && citedNumbers.length) {
            elements.draftCitationsSummary.textContent =
                `${citedNumbers.length} citation marker(s) in draft but no reference list is attached. Add papers to the citation reference set, then draft again.`;
        } else if (!allowed.length) {
            elements.draftCitationsSummary.textContent = 'No citation references attached for this draft.';
        } else {
            elements.draftCitationsSummary.textContent = unresolved.length
                ? `${poolLine}${citedSet.size} cited · ${unresolved.length} undefined marker(s): [${unresolved.join('], [')}]`
                : `${poolLine}${citedSet.size} of ${allowed.length} references cited in this section`;
        }
    }

    if (!elements.draftReferencesPanel) return;
    if (!allowed.length) {
        elements.draftReferencesPanel.innerHTML = citedNumbers.length
            ? `<p class="text-amber-700">Draft cites [${citedNumbers.join('], [')}] but no reference papers are defined. Add papers via “Citation reference set”, then stream the draft again.</p>`
            : '<p class="text-slate-500">References used in the current draft will appear here.</p>';
        return;
    }

    elements.draftReferencesPanel.innerHTML = `
        <p class="text-sm font-semibold text-slate-900 mb-2">References for this section</p>
        <div class="space-y-2">
            ${allowed.map((paper, index) => {
                const number = index + 1;
                const cited = citedSet.has(number);
                return `
                    <div class="rounded-lg border ${cited ? 'border-indigo-200 bg-white' : 'border-slate-200 bg-slate-50'} p-3">
                        <p class="text-sm font-medium text-slate-900">
                            [${number}] ${escapeHtml(paper.title || 'Untitled')}
                            ${cited ? '<span class="ml-2 text-xs text-indigo-600">cited</span>' : '<span class="ml-2 text-xs text-slate-400">not cited</span>'}
                        </p>
                        <p class="text-xs text-slate-500">${escapeHtml((paper.authors || []).join(', ') || 'Unknown authors')} · ${paper.year || 'n.d.'}</p>
                        ${paper.url ? `<a href="${paper.url}" target="_blank" rel="noopener noreferrer" class="text-xs text-indigo-600 hover:text-indigo-700">Open source</a>` : ''}
                    </div>
                `;
            }).join('')}
            ${unresolved.length ? `
                <div class="rounded-lg border border-amber-200 bg-amber-50 p-3">
                    <p class="text-sm font-medium text-amber-800">Undefined citations</p>
                    <p class="text-xs text-amber-700 mt-1">[${unresolved.join('], [')}] appear in the draft but are outside the allowed reference list.</p>
                </div>
            ` : ''}
        </div>
    `;
}

const PANEL_ALIASES = {
    'feature-results': 'feature-discovery',
    'feature-paper-list': 'feature-discovery',
    'feature-author-corpus': 'feature-discovery',
    'feature-blueprint': 'feature-discovery',
    'feature-collections': 'feature-discovery',
};

function resolvePanelId(targetId) {
    return PANEL_ALIASES[targetId] || targetId;
}

function isAsideSectionEnabled(sectionId) {
    const checkbox = document.querySelector(`.sidebar-aside-cb[data-aside-target="${sectionId}"]`);
    return !checkbox || checkbox.checked;
}

function isCollectionBlockEnabled(blockId) {
    const checkbox = document.querySelector(`.sidebar-collection-cb[data-collection-target="${blockId}"]`);
    return !checkbox || checkbox.checked;
}

function applyAsideSectionVisibility() {
    let anyChecked = false;

    elements.sidebarAsideCheckboxes.forEach((checkbox) => {
        const sectionId = checkbox.dataset.asideTarget;
        const section = document.getElementById(sectionId);
        if (checkbox.checked) anyChecked = true;
        if (!section) return;

        if (sectionId === 'styleBlueprintSection') {
            updateStyleBlueprintVisibility();
            return;
        }

        section.classList.toggle('aside-user-hidden', !checkbox.checked);
    });

    const layout = elements.paperSearchLayout || document.querySelector('.paper-search-layout');
    const rightSidebar = document.getElementById('authorCorpusSidebar');
    if (layout) {
        layout.classList.toggle('right-sidebar-hidden', !anyChecked);
    }
    if (rightSidebar) {
        rightSidebar.classList.toggle('aside-user-hidden', !anyChecked);
        rightSidebar.setAttribute('aria-hidden', anyChecked ? 'false' : 'true');
    }

    syncRightSidebarIconStates();
}

function applyCollectionSectionVisibility() {
    const panelCheckbox = document.querySelector('.sidebar-collection-cb[data-collection-target="collectionsSection"]');
    const panel = document.getElementById('collectionsSection');
    if (panel && panelCheckbox) {
        panel.classList.toggle('collection-user-hidden', !panelCheckbox.checked);
    }

    ['collection-block-metadata', 'collection-block-sections', 'collection-block-synthesis', 'collection-block-chat'].forEach((blockClass) => {
        const enabled = isCollectionBlockEnabled(blockClass);
        document.querySelectorAll(`.${blockClass}`).forEach((block) => {
            block.classList.toggle('collection-user-hidden', !enabled);
        });
    });
}

function scrollToTarget(targetId) {
    if (!targetId) return;
    const target = document.getElementById(targetId);
    if (!target) return;
    requestAnimationFrame(() => {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
}

function showWorkspacePanel(targetId, options = {}) {
    const resolvedId = resolvePanelId(targetId);
    const scrollTarget = options.scrollTarget
        || (targetId === 'feature-collections' ? 'collectionsSection' : null);

    if (scrollTarget === 'collectionsSection') {
        const panelCheckbox = document.querySelector('.sidebar-collection-cb[data-collection-target="collectionsSection"]');
        if (panelCheckbox && !panelCheckbox.checked) {
            panelCheckbox.checked = true;
            applyCollectionSectionVisibility();
        }
    }

    elements.workspacePanels.forEach((panel) => {
        const isActive = panel.id === resolvedId;
        panel.classList.toggle('hidden', !isActive);
        if (isActive) {
            panel.classList.add('fade-in');
        }
    });

    elements.sidebarNavButtons.forEach((btn) => {
        const shouldHighlight = btn.dataset.navTarget === resolvedId;
        btn.classList.toggle('bg-indigo-50', shouldHighlight);
        btn.classList.toggle('text-indigo-700', shouldHighlight);
        btn.classList.toggle('text-slate-600', !shouldHighlight);
    });

    if (scrollTarget) {
        scrollToTarget(scrollTarget);
    } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
}

function scrollToSearchResults() {
    const section = document.getElementById('searchResultsSection');
    if (!section) return;
    requestAnimationFrame(() => {
        section.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
}

function scrollToAuthorCorpus() {
    const sidebar = document.getElementById('authorCorpusSidebar');
    if (!sidebar) return;
    requestAnimationFrame(() => {
        sidebar.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
}

function setSidebarCollapsed(collapsed) {
    if (!elements.workspaceShell) return;
    elements.workspaceShell.classList.toggle('sidebar-collapsed', collapsed);
    if (elements.sidebarCollapseBtn) {
        elements.sidebarCollapseBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        elements.sidebarCollapseBtn.title = collapsed ? 'Expand sidebar' : 'Collapse sidebar';
    }
    try {
        localStorage.setItem('rp-sidebar-collapsed', collapsed ? '1' : '0');
    } catch (_) {
        /* ignore storage errors */
    }
}

function setRightSidebarCollapsed(collapsed) {
    const layout = elements.paperSearchLayout || document.querySelector('.paper-search-layout');
    if (!layout) return;
    layout.classList.toggle('right-sidebar-collapsed', collapsed);
    if (elements.rightSidebarCollapseBtn) {
        elements.rightSidebarCollapseBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        elements.rightSidebarCollapseBtn.title = collapsed ? 'Expand right sidebar' : 'Collapse right sidebar';
    }
    syncRightSidebarIconStates();
    try {
        localStorage.setItem('rp-right-sidebar-collapsed', collapsed ? '1' : '0');
    } catch (_) {
        /* ignore storage errors */
    }
}

function isRightSidebarSectionVisible(sectionId) {
    if (!isAsideSectionEnabled(sectionId)) return false;

    const section = document.getElementById(sectionId);
    if (!section) return false;
    if (section.classList.contains('aside-user-hidden')) return false;
    if (section.classList.contains('hidden')) return false;
    if (section.hasAttribute('hidden')) return false;

    // Empty result slots are visually hidden via :empty
    if (section.classList.contains('author-corpus-float-slot') && section.childElementCount === 0) {
        return false;
    }

    return true;
}

function syncRightSidebarIconStates() {
    document.querySelectorAll('.right-sidebar-icon-btn').forEach((btn) => {
        const sectionId = btn.dataset.rightSection;
        const visible = isRightSidebarSectionVisible(sectionId);
        btn.classList.toggle('active', visible);
        btn.classList.toggle('right-sidebar-icon-hidden', !visible);
        btn.hidden = !visible;
        btn.setAttribute('aria-hidden', visible ? 'false' : 'true');
    });
}

function setBulkCheckboxes(group, checked) {
    const selector = group === 'aside' ? '.sidebar-aside-cb' : '.sidebar-collection-cb';
    document.querySelectorAll(selector).forEach((checkbox) => {
        checkbox.checked = checked;
    });
    if (group === 'aside') {
        applyAsideSectionVisibility();
        syncRightSidebarIconStates();
    } else {
        applyCollectionSectionVisibility();
    }
}

function bindSidebarUX() {
    elements.sidebarNavButtons.forEach((button) => {
        button.addEventListener('click', () => {
            showWorkspacePanel(button.dataset.navTarget, {
                scrollTarget: button.dataset.scrollTarget || null,
            });
        });
    });

    elements.sidebarAsideCheckboxes.forEach((checkbox) => {
        checkbox.addEventListener('change', () => {
            applyAsideSectionVisibility();
            syncRightSidebarIconStates();
        });
    });

    elements.sidebarCollectionCheckboxes.forEach((checkbox) => {
        checkbox.addEventListener('change', () => {
            applyCollectionSectionVisibility();
        });
    });

    elements.sidebarCollapseBtn?.addEventListener('click', () => {
        const collapsed = !elements.workspaceShell?.classList.contains('sidebar-collapsed');
        setSidebarCollapsed(collapsed);
    });

    elements.rightSidebarCollapseBtn?.addEventListener('click', () => {
        const layout = elements.paperSearchLayout || document.querySelector('.paper-search-layout');
        const collapsed = !layout?.classList.contains('right-sidebar-collapsed');
        setRightSidebarCollapsed(collapsed);
    });

    document.querySelectorAll('.sidebar-bulk-btn').forEach((button) => {
        button.addEventListener('click', () => {
            const group = button.dataset.bulkGroup;
            const action = button.dataset.bulkAction;
            if (!group || !action) return;
            setBulkCheckboxes(group, action === 'check');
        });
    });

    document.querySelectorAll('.right-sidebar-icon-btn').forEach((button) => {
        button.addEventListener('click', () => {
            const sectionId = button.dataset.rightSection;
            const checkbox = document.querySelector(`.sidebar-aside-cb[data-aside-target="${sectionId}"]`);
            setRightSidebarCollapsed(false);
            if (checkbox && !checkbox.checked) {
                checkbox.checked = true;
                applyAsideSectionVisibility();
                syncRightSidebarIconStates();
            }
            if (sectionId) {
                scrollToTarget(sectionId);
            }
        });
    });

    // Collapsed checkbox rows still toggle via the icon/label click.
    document.querySelectorAll('.sidebar-aside-toggle').forEach((label) => {
        label.addEventListener('click', (event) => {
            if (!elements.workspaceShell?.classList.contains('sidebar-collapsed')) return;
            if (event.target.matches('input[type="checkbox"]')) return;
            const checkbox = label.querySelector('input[type="checkbox"]');
            if (!checkbox) return;
            event.preventDefault();
            checkbox.checked = !checkbox.checked;
            checkbox.dispatchEvent(new Event('change', { bubbles: true }));
        });
    });

    try {
        setSidebarCollapsed(localStorage.getItem('rp-sidebar-collapsed') === '1');
        setRightSidebarCollapsed(localStorage.getItem('rp-right-sidebar-collapsed') === '1');
    } catch (_) {
        setSidebarCollapsed(false);
        setRightSidebarCollapsed(false);
    }
}

function initStreamingSearchState(query) {
    state.streaming = true;
    state.currentSearchResults = [];
    state.papersPage = 1;
    state.papersTitleFilter = '';
    state.selectedPaperKeys = new Set();
    state.lastAgenticSearch = {
        query,
        planned_queries: [],
        total_papers: 0,
        search_log: [],
        follow_up_queries: [],
        papers: [],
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
        case 'result':
            state.lastAgenticSearch = {
                ...event.output,
                statusMessage: null,
            };
            state.currentSearchResults = event.output?.papers || [];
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

    setLoading(elements.searchBtn, true, 'Searching…');
    initStreamingSearchState(query);
    const discoveryPanel = document.getElementById('feature-discovery');
    if (!discoveryPanel || discoveryPanel.classList.contains('hidden')) {
        showWorkspacePanel('feature-discovery');
    }
    renderSearchResults();
    scrollToSearchResults();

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
                skip_synthesis: true,
                sources: selectedSources,
            }),
        });

        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        await consumeAgentStream(response);
    } catch (err) {
        state.streaming = false;
        showError(
            elements.searchProgressContainer,
            err.message || 'Search failed. Is the backend running with Ollama?'
        );
        elements.papersListContainer.innerHTML = '';
    } finally {
        state.streaming = false;
        setLoading(elements.searchBtn, false);
        renderSearchResults();
    }
}

function renderSearchResults() {
    const data = state.lastAgenticSearch;
    if (!data) {
        showEmpty(
            elements.searchProgressContainer,
            'Ask a research question',
            'The agent will plan search queries and find relevant papers. Select papers to open a collection tab.'
        );
        elements.papersListContainer.innerHTML = '';
        return;
    }

    if (!document.getElementById('searchProgressCard')) {
        elements.searchProgressContainer.innerHTML = `
            <div id="searchProgressCard" class="bg-white rounded-xl border border-slate-200 p-6 mb-4 fade-in">
                <h3 class="text-lg font-semibold text-slate-900 mb-1">Search results</h3>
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
            </div>
        `;

        elements.papersListContainer.innerHTML = `
            <div class="flex flex-wrap items-center justify-between gap-3 mb-2">
                <p id="papersCount" class="text-sm text-slate-600"></p>
                <label class="relative block w-full sm:w-72">
                    <span class="sr-only">Filter papers by title</span>
                    <input
                        id="papersTitleFilterInput"
                        type="search"
                        placeholder="Search titles…"
                        autocomplete="off"
                        class="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                    >
                </label>
            </div>
            <div id="selectionBar" class="hidden mb-4 p-3 rounded-xl bg-slate-50 border border-slate-200">
                <div class="flex flex-wrap items-center gap-3">
                    <span id="selectedCount" class="text-sm text-slate-700">0 selected</span>
                    <button id="selectAllPapersBtn" type="button" class="text-sm text-indigo-600 hover:text-indigo-700">Select all</button>
                    <button id="openSelectedBtn" type="button" class="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium">Open collection tab</button>
                </div>
                <p class="text-xs text-slate-500 mt-2">Select papers from any page, then open a collection tab for metadata, synthesis, and chat.</p>
            </div>
            <div id="papersGrid" class="grid grid-cols-1 gap-4"></div>
            <div id="papersPagination"></div>
        `;
    }

    const titleFilterInput = document.getElementById('papersTitleFilterInput');
    if (titleFilterInput && titleFilterInput.value !== state.papersTitleFilter) {
        titleFilterInput.value = state.papersTitleFilter;
    }

    const summaryLine = document.getElementById('agentSummaryLine');
    const status = document.getElementById('agentStatus');
    const plannedSection = document.getElementById('plannedQueriesSection');
    const plannedList = document.getElementById('plannedQueriesList');
    const searchLogSection = document.getElementById('searchLogSection');
    const searchLogList = document.getElementById('searchLogList');
    const followUpSection = document.getElementById('followUpQueriesSection');
    const followUpList = document.getElementById('followUpQueriesList');
    summaryLine.textContent = `${data.total_papers || 0} unique papers · ${elements.searchInput.value.trim()}`;
    updatePapersCountLabel();

    const selectionBar = document.getElementById('selectionBar');
    const selectedCount = document.getElementById('selectedCount');
    updateSelectionUI(selectionBar, selectedCount);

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

function updateSelectionUI(selectionBar = document.getElementById('selectionBar'), selectedCount = document.getElementById('selectedCount')) {
    const hasPapers = state.currentSearchResults.length > 0 && !state.streaming;
    const selectedSize = state.selectedPaperKeys.size;
    const hasSelection = selectedSize > 0;

    if (selectionBar) {
        selectionBar.classList.toggle('hidden', !hasPapers);
    }
    if (selectedCount) {
        selectedCount.textContent = `${selectedSize} selected`;
    }
    if (elements.dockSelectedCount) {
        elements.dockSelectedCount.textContent = String(selectedSize);
    }
    if (elements.selectionDock) {
        elements.selectionDock.classList.toggle('hidden', !hasSelection);
    }
    document.body.classList.toggle('has-selection-dock', hasSelection);
}

function onPaperSelectChange(event) {
    const key = event.target.dataset.paperKey;
    if (event.target.checked) {
        state.selectedPaperKeys.add(key);
    } else {
        state.selectedPaperKeys.delete(key);
    }
    updateSelectionUI();
}

function clearSelectedPapers() {
    state.selectedPaperKeys = new Set();
    document.querySelectorAll('.paper-select').forEach(cb => { cb.checked = false; });
    updateSelectionUI();
}

function selectAllPapers() {
    getFilteredPapers().forEach(paper => state.selectedPaperKeys.add(getPaperKey(paper)));
    document.querySelectorAll('.paper-select').forEach(cb => { cb.checked = true; });
    updateSelectionUI();
}

function onPapersTitleFilterInput(event) {
    const next = event.target.value || '';
    if (next === state.papersTitleFilter) return;
    state.papersTitleFilter = next;
    state.papersPage = 1;
    renderPapersGrid();
    updatePapersCountLabel();
}

function getSelectedPapers() {
    return state.currentSearchResults.filter(paper => state.selectedPaperKeys.has(getPaperKey(paper)));
}

function goToPapersPage(page) {
    const totalPages = getTotalPaperPages();
    const nextPage = Math.min(Math.max(1, page), totalPages);
    if (nextPage === state.papersPage) return;
    state.papersPage = nextPage;
    renderPapersGrid();
    updatePapersCountLabel();
    document.getElementById('papersGrid')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

async function consumeSimpleStream(response, onChunk) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let result = null;

    const handlePart = (part) => {
        const line = part.split('\n').find(l => l.startsWith('data: '));
        if (!line) return;
        try {
            const event = JSON.parse(line.slice(6));
            if (event.type === 'chunk') onChunk(event.chunk || '');
            if (event.type === 'result') result = event.draft || null;
        } catch (err) {
            console.warn('Stream parse error:', err);
        }
    };

    while (true) {
        const { done, value } = await reader.read();
        if (done) {
            buffer += decoder.decode();
            // Flush any final SSE event left without a trailing blank line.
            if (buffer.trim()) {
                buffer.split('\n\n').forEach(part => {
                    if (part.trim()) handlePart(part);
                });
            }
            break;
        }
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        parts.forEach(handlePart);
    }
    return result;
}

function getCollectionPaperId(paper) {
    return String(paper?.id || paper?.external_id || paper?.paper_id || paper?.title || '');
}

function renderCollectionSectionsBlock(tab) {
    const papers = tab.papers || [];
    const statusLine = tab.sectionsLoading
        ? '<span class="text-sm text-indigo-600">Extracting sections…</span>'
        : (tab.sectionsError ? `<span class="text-sm text-red-600">${escapeHtml(tab.sectionsError)}</span>` : '');

    const paperBlocks = papers.map((paper, paperIndex) => {
        const paperId = getCollectionPaperId(paper);
        const status = paper.sections_status || 'pending';
        const items = paper.section_items || [];
        const selected = new Set(paper.selected_section_keys || []);
        const statusLabel = {
            pending: 'Pending',
            loading: 'Loading…',
            ready: 'Ready',
            error: 'Error',
            no_pdf: 'No PDF',
        }[status] || status;

        const checkboxes = items.length
            ? items.map((item) => `
                <label class="flex items-start gap-2 text-sm text-slate-700">
                    <input
                        type="checkbox"
                        class="collection-section-cb mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                        data-tab-id="${escapeHtml(tab.tabId)}"
                        data-paper-id="${escapeHtml(paperId)}"
                        data-section-key="${escapeHtml(item.key)}"
                        ${selected.has(item.key) ? 'checked' : ''}
                    >
                    <span>
                        <span class="font-medium">${escapeHtml(item.heading || item.key)}</span>
                        <span class="text-slate-400 text-xs ml-1">(${(item.body || '').length} chars)</span>
                    </span>
                </label>
            `).join('')
            : `<p class="text-xs text-slate-500">${status === 'no_pdf' ? 'No PDF URL — abstract only if available.' : 'No sections extracted yet.'}</p>`;

        const bulkDisabled = !items.length || tab.sectionsLoading;

        return `
            <article class="border border-slate-200 rounded-xl p-4" data-paper-id="${escapeHtml(paperId)}">
                <div class="flex flex-wrap items-start justify-between gap-2 mb-3">
                    <div>
                        <h4 class="text-sm font-semibold text-slate-900 leading-snug">${escapeHtml(paper.title || 'Untitled')}</h4>
                        <p class="text-xs text-slate-500 mt-0.5">Status: ${escapeHtml(statusLabel)}${paper.sections_error ? ` — ${escapeHtml(paper.sections_error)}` : ''}</p>
                    </div>
                    <div class="flex flex-wrap gap-2 items-center">
                        ${items.length ? `
                            <div class="flex items-center gap-1 mr-1">
                                <button
                                    type="button"
                                    class="collection-sections-bulk-btn text-xs text-indigo-600 hover:text-indigo-700 disabled:opacity-50"
                                    data-bulk-action="check"
                                    data-tab-id="${escapeHtml(tab.tabId)}"
                                    data-paper-id="${escapeHtml(paperId)}"
                                    title="Check all sections"
                                    ${bulkDisabled ? 'disabled' : ''}
                                >All</button>
                                <span class="text-slate-300 text-xs" aria-hidden="true">·</span>
                                <button
                                    type="button"
                                    class="collection-sections-bulk-btn text-xs text-indigo-600 hover:text-indigo-700 disabled:opacity-50"
                                    data-bulk-action="uncheck"
                                    data-tab-id="${escapeHtml(tab.tabId)}"
                                    data-paper-id="${escapeHtml(paperId)}"
                                    title="Uncheck all sections"
                                    ${bulkDisabled ? 'disabled' : ''}
                                >None</button>
                            </div>
                        ` : ''}
                        ${status === 'error' ? `
                            <button
                                type="button"
                                class="collection-retry-extract-btn px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 text-slate-700 hover:bg-slate-50"
                                data-tab-id="${escapeHtml(tab.tabId)}"
                            >Retry extract</button>
                        ` : ''}
                        <button
                            type="button"
                            class="collection-save-sections-btn px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
                            data-tab-id="${escapeHtml(tab.tabId)}"
                            data-paper-id="${escapeHtml(paperId)}"
                            data-paper-index="${paperIndex}"
                            ${bulkDisabled ? 'disabled' : ''}
                        >Save selection</button>
                    </div>
                </div>
                <div class="space-y-2 max-h-48 overflow-y-auto pr-1">${checkboxes}</div>
            </article>
        `;
    }).join('');

    return `
        <div class="collection-block-sections bg-white rounded-xl border border-slate-200 p-6">
            <div class="flex flex-wrap items-center justify-between gap-3 mb-2">
                <h3 class="text-lg font-semibold text-slate-900">Imported sections</h3>
                ${statusLine}
            </div>
            <p class="text-sm text-slate-500 mb-4">
                Mark sections to import for synthesis and chat. Abstract and Conclusion are selected by default when available.
            </p>
            <div class="space-y-3">${paperBlocks || '<p class="text-sm text-slate-500">No papers in this collection.</p>'}</div>
        </div>
    `;
}

function renderCollectionTabPanel(tab) {
    const metadataRows = tab.metadata.map(record => `
        <tr class="border-t border-slate-100">
            <td class="py-2 pr-4 text-sm text-slate-900">${escapeHtml(record.title)}</td>
            <td class="py-2 pr-4 text-sm text-slate-600">${escapeHtml((record.authors || []).join(', '))}</td>
            <td class="py-2 pr-4 text-sm text-slate-600">${escapeHtml(record.year || '')}</td>
            <td class="py-2 text-sm text-slate-600">${record.citation_count ?? ''}</td>
        </tr>
    `).join('');

    const chatMessages = tab.chatHistory.map(msg => `
        <div class="mb-3 ${msg.role === 'user' ? 'text-right' : 'text-left'}">
            <span class="inline-block px-3 py-2 rounded-xl text-sm ${msg.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-800'}">
                ${escapeHtml(msg.content)}
            </span>
        </div>
    `).join('');

    return `
        <div class="space-y-4">
            <div class="collection-block-metadata bg-white rounded-xl border border-slate-200 p-6">
                <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <h3 class="text-lg font-semibold text-slate-900">Extracted metadata</h3>
                    ${tab.metadataLoading ? '<span class="text-sm text-indigo-600">Extracting…</span>' : ''}
                </div>
                ${tab.metadataError ? `<p class="text-sm text-red-600 mb-3">${escapeHtml(tab.metadataError)}</p>` : ''}
                <div class="overflow-x-auto">
                    <table class="min-w-full text-left">
                        <thead>
                            <tr class="text-xs uppercase text-slate-500">
                                <th class="pb-2 pr-4">Title</th>
                                <th class="pb-2 pr-4">Authors</th>
                                <th class="pb-2 pr-4">Year</th>
                                <th class="pb-2">Citations</th>
                            </tr>
                        </thead>
                        <tbody>${metadataRows || '<tr><td colspan="4" class="py-4 text-sm text-slate-500">No metadata yet.</td></tr>'}</tbody>
                    </table>
                </div>
            </div>

            ${renderCollectionSectionsBlock(tab)}

            <div class="collection-block-synthesis bg-white rounded-xl border border-slate-200 p-6">
                <h3 class="text-lg font-semibold text-slate-900 mb-2">Synthesis</h3>
                <p class="text-sm text-slate-500 mb-4">Uses the imported sections you selected above.</p>
                <div class="flex flex-col sm:flex-row gap-2 mb-4">
                    <input
                        type="text"
                        data-tab-id="${tab.tabId}"
                        class="collection-synthesis-focus flex-1 px-4 py-2 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                        placeholder="Optional focus, e.g. methods, limitations, comparisons"
                        value="${escapeHtml(tab.synthesisFocus)}"
                    >
                    <button
                        type="button"
                        data-tab-id="${tab.tabId}"
                        class="collection-synthesize-btn px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium disabled:opacity-50"
                        ${tab.synthesisLoading ? 'disabled' : ''}
                    >${tab.synthesisLoading ? 'Generating…' : tab.synthesis ? 'Regenerate synthesis' : 'Generate synthesis'}</button>
                </div>
                <div class="text-slate-700 whitespace-pre-wrap text-sm leading-relaxed min-h-[4rem]">${escapeHtml(tab.synthesis) || (tab.synthesisLoading ? 'Generating synthesis…' : 'No synthesis yet.')}</div>
            </div>

            <div class="collection-block-chat bg-white rounded-xl border border-slate-200 p-6">
                <h3 class="text-lg font-semibold text-slate-900 mb-4">Chat about these papers</h3>
                <p class="text-sm text-slate-500 mb-3">Answers are grounded in the imported sections you selected.</p>
                <div class="max-h-80 overflow-y-auto mb-4 p-3 rounded-xl bg-slate-50 border border-slate-100">${chatMessages || '<p class="text-sm text-slate-500">Ask questions about methods, themes, or gaps in the selected papers.</p>'}</div>
                <div class="flex gap-2">
                    <input
                        type="text"
                        data-tab-id="${tab.tabId}"
                        class="collection-chat-input flex-1 px-4 py-2 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        placeholder="Ask about methods, themes, gaps…"
                    >
                    <button
                        type="button"
                        data-tab-id="${tab.tabId}"
                        class="collection-chat-send px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-medium"
                    >Send</button>
                </div>
            </div>
        </div>
    `;
}

function renderCollectionWorkspace() {
    if (!elements.collectionWorkspace) return;
    if (elements.collectionsEmpty) {
        elements.collectionsEmpty.classList.toggle('hidden', state.collectionTabs.length > 0);
    }

    if (!state.collectionTabs.length) {
        elements.collectionWorkspace.classList.add('hidden');
        if (elements.collectionTabsBar) elements.collectionTabsBar.innerHTML = '';
        if (elements.collectionTabContent) elements.collectionTabContent.innerHTML = '';
        applyCollectionSectionVisibility();
        return;
    }

    elements.collectionWorkspace.classList.remove('hidden');

    elements.collectionTabsBar.innerHTML = state.collectionTabs.map(tab => {
        const isActive = tab.tabId === state.activeCollectionTabId;
        return `
            <div class="flex items-stretch">
                <button
                    type="button"
                    data-tab-id="${tab.tabId}"
                    class="collection-tab px-4 py-2 rounded-t-lg border border-b-0 text-sm font-medium ${isActive ? 'active border-indigo-300' : 'border-transparent bg-slate-100 text-slate-700 hover:bg-slate-200'}"
                >${escapeHtml(tab.label)}</button>
                <button
                    type="button"
                    data-close-tab-id="${tab.tabId}"
                    class="px-2 py-2 rounded-t-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                    aria-label="Close tab"
                >×</button>
            </div>
        `;
    }).join('');

    const activeTab = getCollectionTab(state.activeCollectionTabId);
    elements.collectionTabContent.innerHTML = activeTab ? renderCollectionTabPanel(activeTab) : '';
    applyCollectionSectionVisibility();
}

function switchCollectionTab(tabId) {
    if (!getCollectionTab(tabId)) return;
    state.activeCollectionTabId = tabId;
    renderCollectionWorkspace();
}

function closeCollectionTab(tabId) {
    const index = state.collectionTabs.findIndex(tab => tab.tabId === tabId);
    if (index === -1) return;

    state.collectionTabs.splice(index, 1);
    if (state.activeCollectionTabId === tabId) {
        const nextTab = state.collectionTabs[index] || state.collectionTabs[index - 1];
        state.activeCollectionTabId = nextTab?.tabId || null;
    }
    renderCollectionWorkspace();
}

async function loadCollectionMetadata(tab) {
    tab.metadataLoading = true;
    tab.metadataError = '';
    renderCollectionWorkspace();

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${tab.collectionId}/metadata`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        tab.metadata = data.records || [];
    } catch (err) {
        tab.metadataError = err.message || 'Failed to extract metadata.';
    } finally {
        tab.metadataLoading = false;
        renderCollectionWorkspace();
    }
}

async function loadCollectionSections(tab) {
    tab.sectionsLoading = true;
    tab.sectionsError = '';
    renderCollectionWorkspace();

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${tab.collectionId}/extract-sections`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        tab.papers = data.papers || tab.papers;
    } catch (err) {
        tab.sectionsError = err.message || 'Failed to extract sections.';
    } finally {
        tab.sectionsLoading = false;
        renderCollectionWorkspace();
    }
}

function collectSelectedSectionKeys(tabId, paperId) {
    const boxes = elements.collectionTabContent?.querySelectorAll('.collection-section-cb');
    if (!boxes) return [];
    return Array.from(boxes)
        .filter((box) => box.dataset.tabId === tabId && box.dataset.paperId === paperId && box.checked)
        .map((box) => box.dataset.sectionKey)
        .filter(Boolean);
}

function setPaperSectionCheckboxes(tabId, paperId, checked) {
    const boxes = elements.collectionTabContent?.querySelectorAll('.collection-section-cb');
    if (!boxes) return;
    boxes.forEach((box) => {
        if (box.dataset.tabId === tabId && box.dataset.paperId === paperId) {
            box.checked = checked;
        }
    });
}

async function savePaperSectionSelection(tabId, paperId) {
    const tab = getCollectionTab(tabId);
    if (!tab || !paperId) return;

    const selected = collectSelectedSectionKeys(tabId, paperId);
    const btn = Array.from(
        elements.collectionTabContent?.querySelectorAll('.collection-save-sections-btn') || []
    ).find((el) => el.dataset.tabId === tabId && el.dataset.paperId === paperId);
    const label = btn?.textContent;
    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Saving…';
    }

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${tab.collectionId}/sections`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                paper_id: paperId,
                selected_section_keys: selected,
            }),
        });
        if (!response.ok) {
            const detail = await response.text();
            throw new Error(detail || `HTTP ${response.status}`);
        }
        const data = await response.json();
        const updated = data.paper;
        tab.papers = (tab.papers || []).map((paper) => (
            getCollectionPaperId(paper) === paperId ? { ...paper, ...updated } : paper
        ));
        if (btn) btn.textContent = 'Saved';
        setTimeout(() => {
            if (btn) btn.textContent = 'Save selection';
        }, 900);
    } catch (err) {
        alert(err.message || 'Failed to save section selection.');
        if (btn && label) btn.textContent = label;
    } finally {
        if (btn) btn.disabled = false;
        renderCollectionWorkspace();
    }
}

async function openSelectedPapersTab() {
    const papers = getSelectedPapers();
    if (!papers.length) {
        alert('Select at least one paper.');
        return;
    }

    const openBtn = document.getElementById('openSelectedBtn');
    const dockOpenBtn = document.getElementById('dockOpenSelectedBtn');
    setLoading(openBtn, true, 'Opening…');
    setLoading(dockOpenBtn, true, 'Opening…');

    try {
        const createRes = await fetch(`${API_BASE_URL}/api/v1/collections`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ papers }),
        });
        if (!createRes.ok) throw new Error(`HTTP ${createRes.status}`);
        const created = await createRes.json();

        const tabId = `tab-${state.nextCollectionTabNum}`;
        state.nextCollectionTabNum += 1;

        const tab = {
            tabId,
            collectionId: created.collection_id,
            label: `${papers.length} paper${papers.length === 1 ? '' : 's'}`,
            papers,
            metadata: [],
            metadataLoading: true,
            metadataError: '',
            sectionsLoading: false,
            sectionsError: '',
            synthesis: '',
            synthesisFocus: '',
            synthesisLoading: false,
            chatHistory: [],
        };

        state.collectionTabs.push(tab);
        state.activeCollectionTabId = tabId;
        clearSelectedPapers();

        renderCollectionWorkspace();
        showWorkspacePanel('feature-discovery', { scrollTarget: 'collectionsSection' });
        await loadCollectionMetadata(tab);
        await loadCollectionSections(tab);
    } catch (err) {
        alert(err.message || 'Failed to open selected papers.');
    } finally {
        setLoading(document.getElementById('openSelectedBtn'), false);
        setLoading(document.getElementById('dockOpenSelectedBtn'), false);
    }
}

async function requestCollectionSynthesis(tabId) {
    const tab = getCollectionTab(tabId);
    if (!tab || tab.synthesisLoading) return;

    const focusInput = elements.collectionTabContent.querySelector(`.collection-synthesis-focus[data-tab-id="${tabId}"]`);
    tab.synthesisFocus = focusInput?.value.trim() || '';
    tab.synthesis = '';
    tab.synthesisLoading = true;
    renderCollectionWorkspace();

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${tab.collectionId}/synthesize/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ focus: tab.synthesisFocus, stream: true }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        await consumeSimpleStream(response, chunk => {
            tab.synthesis += chunk;
            renderCollectionWorkspace();
        });
    } catch (err) {
        tab.synthesis = err.message || 'Synthesis failed.';
    } finally {
        tab.synthesisLoading = false;
        renderCollectionWorkspace();
    }
}

async function sendCollectionChat(tabId) {
    const tab = getCollectionTab(tabId);
    if (!tab) return;

    const input = elements.collectionTabContent.querySelector(`.collection-chat-input[data-tab-id="${tabId}"]`);
    const message = input?.value.trim();
    if (!message) return;

    tab.chatHistory.push({ role: 'user', content: message });
    input.value = '';
    renderCollectionWorkspace();

    const sendBtn = elements.collectionTabContent.querySelector(`.collection-chat-send[data-tab-id="${tabId}"]`);
    setLoading(sendBtn, true, '…');

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/collections/${tab.collectionId}/chat/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message,
                history: tab.chatHistory.slice(0, -1),
                stream: true,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        let reply = '';
        tab.chatHistory.push({ role: 'assistant', content: '' });
        const assistantIndex = tab.chatHistory.length - 1;

        await consumeSimpleStream(response, chunk => {
            reply += chunk;
            tab.chatHistory[assistantIndex].content = reply;
            renderCollectionWorkspace();
        });
    } catch (err) {
        tab.chatHistory.push({ role: 'assistant', content: err.message || 'Chat failed.' });
        renderCollectionWorkspace();
    } finally {
        setLoading(sendBtn, false);
    }
}

function bindSelectionControls() {
    elements.papersListContainer.addEventListener('input', (event) => {
        if (event.target.id === 'papersTitleFilterInput') {
            onPapersTitleFilterInput(event);
        }
    });

    elements.papersListContainer.addEventListener('click', (event) => {
        const downloadBtn = event.target.closest('.download-pdf-btn');
        if (downloadBtn?.dataset.pdfUrl) {
            downloadPaperPdf(downloadBtn.dataset.pdfUrl, downloadBtn.dataset.pdfTitle);
            return;
        }
        const authorBtn = event.target.closest('.author-papers-btn');
        if (authorBtn?.dataset.authorName) {
            searchAuthorPapers(authorBtn.dataset.authorName);
            return;
        }
        if (event.target.id === 'selectAllPapersBtn') {
            selectAllPapers();
        }
        if (event.target.id === 'openSelectedBtn') {
            openSelectedPapersTab();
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

    elements.authorSearchResults?.addEventListener('click', (event) => {
        const button = event.target.closest('.author-result-btn');
        if (button?.dataset.authorId && button?.dataset.authorName) {
            loadAuthorCorpus(button.dataset.authorId, button.dataset.authorName);
        }
    });

    elements.authorCorpusResults?.addEventListener('click', (event) => {
        if (event.target.id === 'selectTopCorpusBtn') {
            state.selectedCorpusPaperIds = new Set(state.authorCorpusPapers.slice(0, 8).map(paper => paper.paper_id));
            renderAuthorCorpus();
            updateBlueprintCorpusSummary();
        }
    });

    elements.authorCorpusResults?.addEventListener('change', (event) => {
        const checkbox = event.target.closest('.corpus-paper-checkbox');
        if (!checkbox?.dataset.paperId) return;
        if (checkbox.checked) {
            state.selectedCorpusPaperIds.add(checkbox.dataset.paperId);
        } else {
            state.selectedCorpusPaperIds.delete(checkbox.dataset.paperId);
        }
        updateBlueprintCorpusSummary();
    });

    elements.selectionDock?.addEventListener('click', (event) => {
        if (event.target.id === 'dockSelectAllBtn') {
            selectAllPapers();
        }
        if (event.target.id === 'dockClearBtn') {
            clearSelectedPapers();
        }
        if (event.target.id === 'dockOpenSelectedBtn') {
            openSelectedPapersTab();
        }
    });

    elements.collectionWorkspace?.addEventListener('click', (event) => {
        const tabButton = event.target.closest('.collection-tab');
        if (tabButton?.dataset.tabId) {
            switchCollectionTab(tabButton.dataset.tabId);
            return;
        }

        const closeButton = event.target.closest('[data-close-tab-id]');
        if (closeButton?.dataset.closeTabId) {
            closeCollectionTab(closeButton.dataset.closeTabId);
            return;
        }

        const synthesizeButton = event.target.closest('.collection-synthesize-btn');
        if (synthesizeButton?.dataset.tabId) {
            requestCollectionSynthesis(synthesizeButton.dataset.tabId);
            return;
        }

        const sectionsBulkBtn = event.target.closest('.collection-sections-bulk-btn');
        if (sectionsBulkBtn?.dataset.tabId && sectionsBulkBtn?.dataset.paperId && sectionsBulkBtn?.dataset.bulkAction) {
            setPaperSectionCheckboxes(
                sectionsBulkBtn.dataset.tabId,
                sectionsBulkBtn.dataset.paperId,
                sectionsBulkBtn.dataset.bulkAction === 'check'
            );
            return;
        }

        const saveSectionsBtn = event.target.closest('.collection-save-sections-btn');
        if (saveSectionsBtn?.dataset.tabId && saveSectionsBtn?.dataset.paperId) {
            savePaperSectionSelection(saveSectionsBtn.dataset.tabId, saveSectionsBtn.dataset.paperId);
            return;
        }

        const retryExtractBtn = event.target.closest('.collection-retry-extract-btn');
        if (retryExtractBtn?.dataset.tabId) {
            const tab = getCollectionTab(retryExtractBtn.dataset.tabId);
            if (tab) loadCollectionSections(tab);
            return;
        }

        const chatSendButton = event.target.closest('.collection-chat-send');
        if (chatSendButton?.dataset.tabId) {
            sendCollectionChat(chatSendButton.dataset.tabId);
        }
    });

    elements.collectionWorkspace?.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter') return;
        const input = event.target.closest('.collection-chat-input');
        if (input?.dataset.tabId) {
            sendCollectionChat(input.dataset.tabId);
        }
    });
}

const LLM_SELECTION_STORAGE_KEY = 'researchpilot.llmSelection';

function llmOptionValue(provider, model) {
    return `${provider}::${model}`;
}

function parseLlmOptionValue(value) {
    const sep = value.indexOf('::');
    if (sep <= 0) return null;
    return {
        provider: value.slice(0, sep),
        model: value.slice(sep + 2),
    };
}

function readStoredLlmSelection() {
    try {
        const raw = localStorage.getItem(LLM_SELECTION_STORAGE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (parsed?.provider && parsed?.model) return parsed;
    } catch {
        /* ignore */
    }
    return null;
}

function storeLlmSelection(provider, model) {
    try {
        localStorage.setItem(
            LLM_SELECTION_STORAGE_KEY,
            JSON.stringify({ provider, model })
        );
    } catch {
        /* ignore */
    }
}

function applyLlmStatusBadges(data) {
    const badges = [elements.llmStatusBadge, elements.stormLlmBadge].filter(Boolean);
    badges.forEach((badge) => {
        if (data.llm_enabled) {
            badge.textContent = `${data.llm_provider || 'LLM'}: ${data.llm_model || 'ready'}`;
            badge.className = 'text-xs px-2.5 py-1 rounded-md bg-green-50 text-green-700 whitespace-nowrap';
        } else {
            badge.textContent = 'No LLM — pull an Ollama model';
            badge.className = 'text-xs px-2.5 py-1 rounded-md bg-amber-50 text-amber-700 whitespace-nowrap';
        }
    });
}

function populateLlmModelSelect(data) {
    const select = elements.llmModelSelect;
    if (!select) return;

    const models = Array.isArray(data.available_models) ? data.available_models : [];
    const currentProvider = data.llm_provider || data.selected?.provider || '';
    const currentModel = data.llm_model || data.selected?.model || '';
    const currentValue = currentProvider && currentModel
        ? llmOptionValue(currentProvider, currentModel)
        : '';

    if (!models.length) {
        select.innerHTML = '<option value="">No models found</option>';
        select.disabled = true;
        return;
    }

    const seen = new Set();
    const options = models.map((item) => {
        const value = llmOptionValue(item.provider, item.model);
        seen.add(value);
        const label = item.provider === 'openai'
            ? `OpenAI · ${item.model}`
            : item.provider === 'openrouter'
                ? `OpenRouter · ${item.model}`
                : `Ollama · ${item.model}`;
        return `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`;
    });

    if (currentValue && !seen.has(currentValue)) {
        options.unshift(
            `<option value="${escapeHtml(currentValue)}">${escapeHtml(`${currentProvider}: ${currentModel}`)}</option>`
        );
    }

    select.innerHTML = options.join('');
    select.disabled = false;
    if (currentValue) {
        select.value = currentValue;
    }
}

async function setLlmModel(provider, model) {
    const response = await fetch(`${API_BASE_URL}/api/v1/agents/llm`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider, model }),
    });
    if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || `HTTP ${response.status}`);
    }
    const data = await response.json();
    storeLlmSelection(provider, model);
    applyLlmStatusBadges(data);
    populateLlmModelSelect(data);
    return data;
}

async function loadLlmStatus() {
    const badges = [elements.llmStatusBadge, elements.stormLlmBadge].filter(Boolean);
    if (!badges.length && !elements.llmModelSelect) return;
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/agents/status`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        let data = await response.json();

        const stored = readStoredLlmSelection();
        const available = data.available_models || [];
        if (stored?.provider && stored?.model) {
            const match = available.some(
                (item) => item.provider === stored.provider && item.model === stored.model
            );
            const already =
                data.selected?.provider === stored.provider
                && data.selected?.model === stored.model;
            if (match && !already) {
                try {
                    data = await setLlmModel(stored.provider, stored.model);
                } catch {
                    /* keep server status if restore fails */
                }
            }
        }

        applyLlmStatusBadges(data);
        populateLlmModelSelect(data);
    } catch {
        badges.forEach((badge) => {
            badge.textContent = 'Backend offline';
            badge.className = 'text-xs px-2.5 py-1 rounded-md bg-red-50 text-red-700 whitespace-nowrap';
        });
        if (elements.llmModelSelect) {
            elements.llmModelSelect.innerHTML = '<option value="">Backend offline</option>';
            elements.llmModelSelect.disabled = true;
        }
    }
}

function bindLlmModelSelect() {
    elements.llmModelSelect?.addEventListener('change', async (event) => {
        const parsed = parseLlmOptionValue(event.target.value);
        if (!parsed) return;
        const select = elements.llmModelSelect;
        select.disabled = true;
        try {
            await setLlmModel(parsed.provider, parsed.model);
        } catch (err) {
            alert(err.message || 'Failed to switch model.');
            await loadLlmStatus();
        } finally {
            if (select && select.options.length) select.disabled = false;
        }
    });
}

function setStormProgress(message) {
    if (!elements.stormProgress) return;
    elements.stormProgress.classList.remove('hidden');
    elements.stormProgress.textContent = message;
}

function importanceClass(level) {
    const value = String(level || 'medium').toLowerCase();
    if (value === 'high') return 'storm-importance-high';
    if (value === 'low') return 'storm-importance-low';
    return 'storm-importance-medium';
}

function renderOutlineTree(sections, depth = 0) {
    if (!sections?.length) return '<p class="text-sm text-slate-500">No outline sections yet.</p>';
    return `
        <ul class="space-y-2 ${depth ? 'mt-2 ml-4 border-l border-slate-200 pl-3' : ''}">
            ${sections.map((section) => `
                <li>
                    <p class="text-sm font-medium text-slate-900">${escapeHtml(section.name || '')}</p>
                    ${section.brief ? `<p class="text-sm text-slate-600">${escapeHtml(section.brief)}</p>` : ''}
                    ${renderOutlineTree(section.children || [], depth + 1)}
                </li>
            `).join('')}
        </ul>
    `;
}

let stormMindMapNetwork = null;

const STORM_MINDMAP_GROUPS = {
    topic: { color: '#4f46e5', label: 'Topic' },
    perspective: { color: '#6366f1', label: 'Perspective' },
    questions: { color: '#818cf8', label: 'Questions' },
    findings: { color: '#10b981', label: 'Findings' },
    unknowns: { color: '#f59e0b', label: 'Unknowns' },
    question: { color: '#a5b4fc', label: 'Question' },
    finding: { color: '#34d399', label: 'Finding' },
    unknown: { color: '#fbbf24', label: 'Unknown' },
    future: { color: '#0f172a', label: 'Future' },
    gap: { color: '#ef4444', label: 'Gap' },
};

function buildStormMindMapGraphFromSession(session) {
    const topic = session?.research_goal?.topic || session?.topic || 'Research topic';
    const nodes = [{ id: 'topic', label: topic.slice(0, 48), group: 'topic', title: topic }];
    const edges = [];
    const discussions = session?.expert_discussions || [];
    const perspectives = session?.perspectives || [];

    const items = discussions.length
        ? discussions.map((d) => ({
            id: d.perspective_id,
            label: d.perspective_label || 'Perspective',
            discussion: d,
        }))
        : perspectives.map((p) => ({
            id: p.id,
            label: p.label || 'Perspective',
            discussion: null,
        }));

    items.forEach((item, idx) => {
        const pid = `perspective-${item.id || idx}`;
        nodes.push({ id: pid, label: String(item.label).slice(0, 36), group: 'perspective', title: item.label });
        edges.push({ id: `e-topic-${pid}`, source: 'topic', target: pid, label: 'perspective' });

        const discussion = item.discussion || {};
        const questions = (discussion.turns || []).filter((t) => t.role === 'writer').map((t) => t.content || '');
        const findings = (discussion.turns || []).filter((t) => t.role === 'expert');
        const unknowns = [];
        findings.forEach((f) => unknowns.push(...(f.missing_evidence || [])));

        const categories = [
            ['questions', 'Questions', 'questions', 'question', questions.slice(0, 4)],
            ['findings', 'Findings', 'findings', 'finding', findings.slice(0, 3).map((f) => `[${f.confidence || 'medium'}] ${f.content || ''}`)],
            ['unknowns', 'Unknowns', 'unknowns', 'unknown', (unknowns.slice(0, 4).length ? unknowns.slice(0, 4) : (discussion.turns ? ['Evidence still insufficient'] : []))],
        ];

        categories.forEach(([key, label, group, leafGroup, values]) => {
            if (!values.length) return;
            const catId = `${pid}-${key}`;
            nodes.push({ id: catId, label, group, title: `${item.label} · ${label}` });
            edges.push({ id: `e-${pid}-${catId}`, source: pid, target: catId, label: '' });
            values.forEach((value, leafIdx) => {
                const leafId = `${catId}-${leafIdx}`;
                nodes.push({ id: leafId, label: String(value).slice(0, 42), group: leafGroup, title: value });
                edges.push({ id: `e-${catId}-${leafId}`, source: catId, target: leafId, label: '' });
            });
        });
    });

    nodes.push({ id: 'future-research', label: 'Future Research', group: 'future', title: 'Prioritized knowledge gaps' });
    edges.push({ id: 'e-topic-future', source: 'topic', target: 'future-research', label: 'next' });
    (session?.knowledge_gaps || []).slice(0, 8).forEach((gap, gapIdx) => {
        const text = gap.gap || '';
        const importance = gap.importance || 'medium';
        const gapId = `gap-${gapIdx}`;
        nodes.push({
            id: gapId,
            label: `(${importance}) ${text}`.slice(0, 42),
            group: 'gap',
            title: `[${importance}] ${text}`,
        });
        edges.push({ id: `e-future-${gapId}`, source: 'future-research', target: gapId, label: importance });
    });

    return { nodes, edges };
}

function renderStormMindMapPanel(session) {
    const graph = (session?.mind_map_graph?.nodes?.length)
        ? session.mind_map_graph
        : (session?.perspectives?.length || session?.expert_discussions?.length
            ? buildStormMindMapGraphFromSession(session)
            : null);

    if (!graph?.nodes?.length) {
        return `
            <div class="storm-mindmap-wrap">
                <div class="storm-mindmap-empty">
                    <p class="font-medium text-slate-700 mb-1">No mind map yet</p>
                    <p>Run STORM or generate a mind map from discovered perspectives and interviews.</p>
                </div>
            </div>
        `;
    }

    const legend = Object.entries(STORM_MINDMAP_GROUPS)
        .filter(([key]) => ['topic', 'perspective', 'question', 'finding', 'unknown', 'future', 'gap'].includes(key))
        .map(([key, meta]) => `
            <span class="storm-mindmap-legend-item">
                <span class="storm-mindmap-swatch" style="background:${meta.color}"></span>${meta.label}
            </span>
        `).join('');

    return `
        <div class="storm-mindmap-wrap">
            <div class="storm-mindmap-toolbar">
                <div>
                    <p class="text-sm font-semibold text-slate-900">Interactive research mind map</p>
                    <p class="text-xs text-slate-500 mt-0.5">${graph.nodes.length} nodes · ${graph.edges.length} links · drag to explore</p>
                </div>
                <div class="flex flex-wrap items-center gap-2">
                    <div class="storm-mindmap-legend">${legend}</div>
                    <button type="button" id="stormGenerateMindMapBtn" class="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium">
                        Refresh graph
                    </button>
                    <button type="button" id="stormFitMindMapBtn" class="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-white text-slate-700 text-xs font-medium">
                        Fit view
                    </button>
                </div>
            </div>
            <div id="stormMindMapCanvas" class="storm-mindmap-canvas" data-has-graph="1"></div>
            ${session?.mind_map ? `<details class="border-t border-slate-200"><summary class="cursor-pointer px-4 py-2 text-xs font-medium text-slate-500 hover:bg-slate-50">Text outline</summary><pre class="text-xs bg-slate-900 text-slate-100 p-4 overflow-x-auto whitespace-pre-wrap leading-relaxed m-0">${escapeHtml(session.mind_map)}</pre></details>` : ''}
        </div>
    `;
}

function destroyStormMindMapNetwork() {
    if (stormMindMapNetwork) {
        stormMindMapNetwork.destroy();
        stormMindMapNetwork = null;
    }
}

function mountStormMindMapGraph(session) {
    const canvas = document.getElementById('stormMindMapCanvas');
    if (!canvas) return;
    if (typeof vis === 'undefined') {
        canvas.innerHTML = '<div class="storm-mindmap-empty">Graph library failed to load. Check network access to unpkg.com, then refresh.</div>';
        return;
    }

    const graph = (session?.mind_map_graph?.nodes?.length)
        ? session.mind_map_graph
        : buildStormMindMapGraphFromSession(session || {});

    if (!graph?.nodes?.length) return;

    destroyStormMindMapNetwork();

    const nodes = new vis.DataSet(graph.nodes.map((node) => {
        const meta = STORM_MINDMAP_GROUPS[node.group] || { color: '#94a3b8' };
        const isHub = ['topic', 'perspective', 'future', 'questions', 'findings', 'unknowns'].includes(node.group);
        return {
            id: node.id,
            label: node.label,
            title: node.title || node.label,
            group: node.group,
            shape: node.group === 'topic' ? 'hexagon' : (isHub ? 'box' : 'dot'),
            color: {
                background: meta.color,
                border: meta.color,
                highlight: { background: '#fff', border: meta.color },
            },
            font: {
                color: isHub || node.group === 'topic' ? '#fff' : '#0f172a',
                size: node.group === 'topic' ? 16 : 12,
                face: 'Plus Jakarta Sans, system-ui, sans-serif',
            },
            borderWidth: 1,
            size: node.group === 'topic' ? 28 : (isHub ? 20 : 12),
            margin: 10,
        };
    }));

    const edges = new vis.DataSet(graph.edges.map((edge) => ({
        id: edge.id || `${edge.source}->${edge.target}`,
        from: edge.source || edge.from,
        to: edge.target || edge.to,
        label: edge.label || '',
        color: { color: '#cbd5e1', highlight: '#6366f1' },
        font: { size: 9, color: '#94a3b8', strokeWidth: 0 },
        arrows: { to: { enabled: true, scaleFactor: 0.6 } },
        smooth: { enabled: true, type: 'continuous', roundness: 0.5 },
    })));

    stormMindMapNetwork = new vis.Network(canvas, { nodes, edges }, {
        interaction: {
            hover: true,
            tooltipDelay: 120,
            navigationButtons: true,
            keyboard: true,
            zoomView: true,
            dragNodes: true,
        },
        physics: {
            enabled: true,
            solver: 'forceAtlas2Based',
            stabilization: { enabled: true, iterations: 260, fit: true },
            forceAtlas2Based: {
                gravitationalConstant: -55,
                centralGravity: 0.008,
                springLength: 95,
                springConstant: 0.08,
                avoidOverlap: 0.7,
            },
        },
        layout: { improvedLayout: true },
        nodes: {
            shadow: { enabled: true, color: 'rgba(15,23,42,0.12)', size: 6, x: 0, y: 2 },
        },
        edges: {
            width: 1.4,
            selectionWidth: 2,
        },
    });

    requestAnimationFrame(() => {
        stormMindMapNetwork?.fit({ animation: { duration: 450, easingFunction: 'easeInOutQuad' } });
    });
}

function bindStormMindMapControls(session) {
    document.getElementById('stormGenerateMindMapBtn')?.addEventListener('click', () => {
        regenerateStormMindMap();
    });
    document.getElementById('stormFitMindMapBtn')?.addEventListener('click', () => {
        stormMindMapNetwork?.fit({ animation: { duration: 350, easingFunction: 'easeInOutQuad' } });
    });
}

async function regenerateStormMindMap() {
    const session = state.stormSession;
    if (!session?.session_id) {
        // Local-only rebuild when no server session graph exists yet.
        const graph = buildStormMindMapGraphFromSession(session || {});
        state.stormSession = { ...(session || {}), mind_map_graph: graph };
        state.stormPreferredTab = 'map';
        renderStormReport(state.stormSession, { preferredTab: 'map' });
        return;
    }

    setStormProgress('Generating mind map graph…');
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/storm/mindmap`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: session.session_id }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.stormSession = {
            ...session,
            mind_map: data.mind_map,
            mind_map_graph: data.mind_map_graph,
        };
        setStormProgress('Mind map ready.');
        state.stormPreferredTab = 'map';
        renderStormReport(state.stormSession, { preferredTab: 'map' });
    } catch (err) {
        // Fall back to client-side graph so the UI still works offline.
        const graph = buildStormMindMapGraphFromSession(session);
        state.stormSession = { ...session, mind_map_graph: graph };
        setStormProgress(err.message || 'Using local mind map graph.');
        renderStormReport(state.stormSession, { preferredTab: 'map' });
    }
}

function bindStormTabs(root, preferredTab = null) {
    if (!root) return;
    const buttons = [...root.querySelectorAll('.storm-tab-btn')];
    const panels = [...root.querySelectorAll('.storm-panel')];
    if (!buttons.length) return;

    const activate = (tabId) => {
        const exists = buttons.some((btn) => btn.dataset.stormTab === tabId);
        const resolved = exists ? tabId : buttons[0].dataset.stormTab;
        buttons.forEach((btn) => btn.classList.toggle('active', btn.dataset.stormTab === resolved));
        panels.forEach((panel) => panel.classList.toggle('active', panel.dataset.stormPanel === resolved));
        state.stormPreferredTab = resolved;
        if (resolved === 'map') {
            requestAnimationFrame(() => mountStormMindMapGraph(state.stormSession));
        }
    };

    buttons.forEach((button) => {
        button.addEventListener('click', () => activate(button.dataset.stormTab));
    });

    activate(preferredTab || state.stormPreferredTab || buttons[0].dataset.stormTab);
}

function stormRoleLabel(role) {
    return role === 'writer' ? 'Curious Writer' : 'Subject Matter Expert';
}

function renderStormChatBubble(turn) {
    const role = turn.role === 'writer' ? 'writer' : 'expert';
    const chips = [];
    if (role === 'expert' && turn.confidence) {
        chips.push(`<span class="storm-chat-chip">Confidence: ${escapeHtml(turn.confidence)}</span>`);
    }
    if ((turn.citations || []).length) {
        chips.push(`<span class="storm-chat-chip">Cited: ${escapeHtml((turn.citations || []).join('; '))}</span>`);
    }
    if ((turn.missing_evidence || []).length) {
        chips.push(`<span class="storm-chat-chip warn">Missing: ${escapeHtml((turn.missing_evidence || []).join('; '))}</span>`);
    }
    return `
        <div class="storm-chat-bubble-row ${role}">
            <div class="storm-chat-bubble ${role}">
                <div class="storm-chat-bubble-meta">
                    <span class="storm-chat-bubble-name">${stormRoleLabel(role)}</span>
                </div>
                <div class="storm-chat-bubble-body">${escapeHtml(turn.content || '')}</div>
                ${chips.length ? `<div class="storm-chat-meta-chips">${chips.join('')}</div>` : ''}
            </div>
        </div>
    `;
}

function renderStormExpertChat(data, options = {}) {
    const perspectives = data.perspectives || [];
    const discussions = data.expert_discussions || [];
    const discussionByPerspective = Object.fromEntries(
        discussions.map((d) => [d.perspective_id, d])
    );

    let activeId = options.activePerspectiveId
        || state.stormActiveChatPerspectiveId
        || discussions[0]?.perspective_id
        || perspectives[0]?.id
        || null;

    if (activeId && !perspectives.some((p) => p.id === activeId) && !discussionByPerspective[activeId]) {
        activeId = discussions[0]?.perspective_id || perspectives[0]?.id || null;
    }
    state.stormActiveChatPerspectiveId = activeId;

    const activePerspective = perspectives.find((p) => p.id === activeId)
        || {
            id: activeId,
            label: discussionByPerspective[activeId]?.perspective_label || 'Perspective',
            expert_persona: discussionByPerspective[activeId]?.expert_persona || '',
        };
    const activeDiscussion = discussionByPerspective[activeId];
    const turns = activeDiscussion?.turns || [];
    const canInterview = Boolean(data.session_id && activeId && !state.stormStreaming);
    const typing = Boolean(options.typingLabel);

    const sidebar = perspectives.map((p) => {
        const hasChat = Boolean(discussionByPerspective[p.id]?.turns?.length);
        return `
            <button type="button"
                class="storm-chat-perspective-btn ${p.id === activeId ? 'active' : ''}"
                data-storm-chat-perspective="${escapeHtml(p.id)}">
                <span class="block truncate">${escapeHtml(p.label)}</span>
                <span class="block text-[11px] font-normal mt-0.5 ${hasChat ? 'text-emerald-600' : 'text-slate-400'}">
                    ${hasChat ? 'Conversation ready' : 'Not interviewed yet'}
                </span>
            </button>
        `;
    }).join('') || '<p class="text-xs text-slate-500 px-2 py-3">Discover perspectives first.</p>';

    const transcript = turns.length
        ? turns.map(renderStormChatBubble).join('')
        : `<div class="storm-chat-empty">
                <p class="font-medium text-slate-700 mb-1">No conversation yet</p>
                <p>Run an interview so the Curious Writer can question the Subject Matter Expert on this perspective.</p>
           </div>`;

    return `
        <div class="mb-3 flex flex-wrap items-center gap-2 text-sm text-slate-600">
            <span class="storm-chat-role-pill writer"><span class="storm-chat-role-dot"></span>Curious Writer</span>
            <span class="text-slate-400">asks</span>
            <span class="storm-chat-role-pill expert"><span class="storm-chat-role-dot"></span>Subject Matter Expert</span>
            <span class="text-xs text-slate-400">— grounded in retrieved papers when available</span>
        </div>
        <div class="storm-chat-shell">
            <aside class="storm-chat-sidebar">
                <p class="text-[11px] font-semibold uppercase tracking-wide text-slate-400 px-2 mb-2">Perspectives</p>
                ${sidebar}
            </aside>
            <div class="storm-chat-main">
                <div class="storm-chat-header">
                    <div>
                        <p class="text-sm font-semibold text-slate-900">${escapeHtml(activePerspective.label || 'Select a perspective')}</p>
                        <p class="text-xs text-slate-500 mt-0.5">SME: ${escapeHtml(activePerspective.expert_persona || activeDiscussion?.expert_persona || 'Subject matter expert')}</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <span class="storm-chat-role-pill writer"><span class="storm-chat-role-dot"></span>CW</span>
                        <span class="text-slate-300">vs</span>
                        <span class="storm-chat-role-pill expert"><span class="storm-chat-role-dot"></span>SME</span>
                    </div>
                </div>
                <div class="storm-chat-transcript" id="stormChatTranscript">
                    ${transcript}
                    ${typing ? `<div class="storm-chat-typing">${escapeHtml(options.typingLabel)}</div>` : ''}
                </div>
                <div class="storm-chat-footer">
                    <p class="text-xs text-slate-500">
                        ${turns.length ? `${Math.ceil(turns.length / 2)} exchange(s) · ${turns.length} messages` : 'Interview this perspective to start the chat.'}
                    </p>
                    <button type="button"
                        id="stormInterviewBtn"
                        class="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                        data-perspective-id="${escapeHtml(activeId || '')}"
                        ${canInterview ? '' : 'disabled'}>
                        ${activeDiscussion?.turns?.length ? 'Re-run interview' : 'Start interview'}
                    </button>
                </div>
            </div>
        </div>
    `;
}

function bindStormExpertChat(root, data) {
    if (!root) return;
    root.querySelectorAll('[data-storm-chat-perspective]').forEach((button) => {
        button.addEventListener('click', () => {
            state.stormActiveChatPerspectiveId = button.dataset.stormChatPerspective;
            state.stormPreferredTab = 'chat';
            renderStormReport(state.stormSession || data, { preferredTab: 'chat' });
        });
    });
    const interviewBtn = root.querySelector('#stormInterviewBtn');
    interviewBtn?.addEventListener('click', () => {
        const perspectiveId = interviewBtn.dataset.perspectiveId;
        if (perspectiveId) runStormPerspectiveInterview(perspectiveId);
    });
    const transcript = root.querySelector('#stormChatTranscript');
    if (transcript) transcript.scrollTop = transcript.scrollHeight;
}

function ensureStormDiscussion(perspectiveId, meta = {}) {
    if (!state.stormSession) state.stormSession = {};
    if (!Array.isArray(state.stormSession.expert_discussions)) {
        state.stormSession.expert_discussions = [];
    }
    let discussion = state.stormSession.expert_discussions.find((d) => d.perspective_id === perspectiveId);
    if (!discussion) {
        const perspective = (state.stormSession.perspectives || []).find((p) => p.id === perspectiveId);
        discussion = {
            perspective_id: perspectiveId,
            perspective_label: meta.perspective_label || perspective?.label || 'Perspective',
            expert_persona: meta.expert_persona || perspective?.expert_persona || '',
            conversation_id: meta.conversation_id || '',
            turns: [],
            papers_used: [],
        };
        state.stormSession.expert_discussions.push(discussion);
    }
    return discussion;
}

function renderStormReport(data, options = {}) {
    if (!elements.stormOutput) return;
    state.stormSession = { ...(state.stormSession || {}), ...data };
    const goal = data.research_goal || state.stormSession.research_goal || {};
    const perspectives = data.perspectives || state.stormSession.perspectives || [];
    const gaps = data.knowledge_gaps || [];
    const roadmap = data.research_roadmap || [];
    const suggested = data.suggested_next_papers || [];
    const discussions = data.expert_discussions || state.stormSession.expert_discussions || [];
    const merged = {
        ...state.stormSession,
        ...data,
        research_goal: goal,
        perspectives,
        expert_discussions: discussions,
        knowledge_gaps: gaps,
        research_roadmap: roadmap,
        suggested_next_papers: suggested,
    };
    state.stormSession = merged;
    const hasFullRun = discussions.length || gaps.length || roadmap.length || merged.mind_map;
    const preferredTab = options.preferredTab || state.stormPreferredTab;

    const tabs = [
        { id: 'overview', label: 'Overview', show: true },
        { id: 'perspectives', label: `Perspectives (${perspectives.length})`, show: perspectives.length > 0 },
        { id: 'chat', label: `Expert Chat${discussions.length ? ` (${discussions.length})` : ''}`, show: perspectives.length > 0 },
        { id: 'gaps', label: `Gaps (${gaps.length})`, show: gaps.length > 0 },
        { id: 'roadmap', label: `Roadmap (${roadmap.length})`, show: roadmap.length > 0 },
        { id: 'map', label: 'Mind map', show: Boolean(merged.mind_map || merged.mind_map_graph?.nodes?.length || perspectives.length) },
        { id: 'papers', label: `Next papers (${suggested.length})`, show: suggested.length > 0 },
        { id: 'outline', label: 'Outline', show: Boolean(merged.outline) },
        { id: 'report', label: 'Markdown', show: Boolean(merged.report_markdown) },
    ].filter((tab) => tab.show);

    const assumptions = (goal.assumptions || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')
        || '<li class="text-slate-500">None listed</li>';
    const ambiguous = (goal.ambiguous_terms || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')
        || '<li class="text-slate-500">None listed</li>';

    const perspectiveHtml = perspectives.map((p) => `
        <article class="rounded-xl border border-slate-200 p-4 hover:border-indigo-200 transition">
            <div class="flex items-start justify-between gap-3 mb-2">
                <h4 class="font-semibold text-slate-900">${escapeHtml(p.label)}</h4>
                <span class="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 shrink-0">#${escapeHtml(p.priority)}</span>
            </div>
            <p class="text-sm text-slate-600">${escapeHtml(p.description)}</p>
            <div class="mt-3 pt-3 border-t border-slate-100 space-y-1">
                <p class="text-xs text-slate-500"><span class="font-medium text-slate-700">Why it matters:</span> ${escapeHtml(p.why_it_matters || '—')}</p>
                <p class="text-xs text-slate-500"><span class="font-medium text-slate-700">Subject Matter Expert:</span> ${escapeHtml(p.expert_persona || '—')}</p>
            </div>
            <button type="button" class="mt-3 text-xs font-medium text-indigo-600 hover:text-indigo-700" data-open-storm-chat="${escapeHtml(p.id)}">
                Open Expert Chat →
            </button>
        </article>
    `).join('') || '<p class="text-sm text-slate-500">No perspectives yet.</p>';

    const chatHtml = renderStormExpertChat(merged, {
        activePerspectiveId: state.stormActiveChatPerspectiveId,
        typingLabel: options.typingLabel || null,
    });

    const gapsHtml = gaps.map((g) => `
        <li class="rounded-xl border border-slate-200 p-3 flex gap-3">
            <span class="shrink-0 text-[11px] font-semibold px-2 py-1 rounded-md h-fit ${importanceClass(g.importance)}">
                ${escapeHtml((g.importance || 'medium').toUpperCase())}
            </span>
            <div>
                <p class="text-sm text-slate-800">${escapeHtml(g.gap || '')}</p>
                <p class="text-xs text-slate-500 mt-1">${escapeHtml((g.gap_type || '').replaceAll('_', ' '))}${g.notes ? ` · ${escapeHtml(g.notes)}` : ''}</p>
            </div>
        </li>
    `).join('') || '<p class="text-sm text-slate-500">No gaps identified yet.</p>';

    const roadmapHtml = roadmap.map((t, idx) => `
        <article class="rounded-xl border border-slate-200 p-4">
            <div class="flex items-start justify-between gap-3 mb-2">
                <h4 class="font-medium text-slate-900">Task ${idx + 1}</h4>
                <span class="text-[11px] font-semibold px-2 py-1 rounded-md ${importanceClass(t.priority)}">${escapeHtml((t.priority || 'medium').toUpperCase())}</span>
            </div>
            <p class="text-sm text-slate-800">${escapeHtml(t.objective || '')}</p>
            <dl class="mt-3 grid sm:grid-cols-2 gap-2 text-sm">
                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Evidence needed</dt><dd class="text-slate-600">${escapeHtml(t.required_evidence || '—')}</dd></div>
                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Expected output</dt><dd class="text-slate-600">${escapeHtml(t.expected_output || '—')}</dd></div>
            </dl>
            ${(t.dependencies || []).length ? `<p class="text-xs text-slate-500 mt-2">Depends on: ${escapeHtml((t.dependencies || []).join('; '))}</p>` : ''}
        </article>
    `).join('') || '<p class="text-sm text-slate-500">No roadmap tasks yet.</p>';

    const suggestedHtml = suggested.map((s) => `
        <li class="rounded-xl border border-slate-200 p-3">
            <p class="text-sm font-medium text-slate-900">
                ${s.known_title ? `Read: ${escapeHtml(s.known_title)}` : `Search: ${escapeHtml(s.query || '')}`}
            </p>
            <p class="text-sm text-slate-600 mt-1">${escapeHtml(s.rationale || '')}</p>
            ${s.perspective_label ? `<p class="text-xs text-slate-400 mt-1">${escapeHtml(s.perspective_label)}</p>` : ''}
        </li>
    `).join('') || '<p class="text-sm text-slate-500">No retrieval suggestions yet.</p>';

    elements.stormOutput.innerHTML = `
        <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div class="px-5 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h3 class="font-semibold text-slate-900">Research dossier</h3>
                    <p class="text-xs text-slate-500 mt-0.5">Session ${escapeHtml(merged.session_id || '—')}${hasFullRun ? '' : ' · perspectives preview'}</p>
                </div>
                <div class="flex flex-wrap gap-2 text-xs">
                    <span class="px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">${perspectives.length} perspectives</span>
                    <span class="px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700">${discussions.length} chats</span>
                    <span class="px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">${gaps.length} gaps</span>
                </div>
            </div>

            <div class="px-4 pt-3 overflow-x-auto">
                <div class="flex gap-2 min-w-max pb-1">
                    ${tabs.map((tab) => `
                        <button type="button" class="storm-tab-btn px-3 py-1.5 rounded-lg border border-transparent text-sm font-medium text-slate-600 hover:bg-slate-50" data-storm-tab="${tab.id}">
                            ${escapeHtml(tab.label)}
                        </button>
                    `).join('')}
                </div>
            </div>

            <div class="p-5">
                <div class="storm-panel" data-storm-panel="overview">
                    <div class="grid lg:grid-cols-2 gap-4">
                        <div class="rounded-xl border border-slate-200 p-4">
                            <h4 class="text-sm font-semibold text-slate-900 mb-3">Research goal</h4>
                            <dl class="space-y-2 text-sm">
                                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Topic</dt><dd class="text-slate-800">${escapeHtml(goal.topic || '—')}</dd></div>
                                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Domain</dt><dd class="text-slate-800">${escapeHtml(goal.domain || '—')}</dd></div>
                                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Intended outcome</dt><dd class="text-slate-800">${escapeHtml(goal.intended_outcome || '—')}</dd></div>
                                <div><dt class="text-xs uppercase tracking-wide text-slate-400">Confidence</dt><dd class="text-slate-800">${escapeHtml(goal.confidence || 'medium')}</dd></div>
                            </dl>
                        </div>
                        <div class="grid gap-4">
                            <div class="rounded-xl border border-slate-200 p-4">
                                <h4 class="text-sm font-semibold text-slate-900 mb-2">Assumptions</h4>
                                <ul class="list-disc pl-5 space-y-1 text-sm text-slate-700">${assumptions}</ul>
                            </div>
                            <div class="rounded-xl border border-slate-200 p-4">
                                <h4 class="text-sm font-semibold text-slate-900 mb-2">Ambiguous terms</h4>
                                <ul class="list-disc pl-5 space-y-1 text-sm text-slate-700">${ambiguous}</ul>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="storm-panel" data-storm-panel="perspectives">
                    <div class="grid gap-3 md:grid-cols-2">${perspectiveHtml}</div>
                </div>

                <div class="storm-panel" data-storm-panel="chat">
                    ${chatHtml}
                </div>

                <div class="storm-panel" data-storm-panel="gaps">
                    <ul class="space-y-3">${gapsHtml}</ul>
                </div>

                <div class="storm-panel" data-storm-panel="roadmap">
                    <div class="space-y-3">${roadmapHtml}</div>
                </div>

                <div class="storm-panel" data-storm-panel="map">
                    ${renderStormMindMapPanel(merged)}
                </div>

                <div class="storm-panel" data-storm-panel="papers">
                    <ul class="space-y-3">${suggestedHtml}</ul>
                </div>

                <div class="storm-panel" data-storm-panel="outline">
                    ${renderOutlineTree(merged.outline?.sections || [])}
                </div>

                <div class="storm-panel" data-storm-panel="report">
                    <pre class="text-xs sm:text-sm bg-slate-50 border border-slate-200 rounded-xl p-4 overflow-x-auto whitespace-pre-wrap max-h-[32rem] leading-relaxed">${escapeHtml(merged.report_markdown || '')}</pre>
                </div>
            </div>
        </div>
    `;

    bindStormTabs(elements.stormOutput, preferredTab);
    bindStormExpertChat(elements.stormOutput, merged);
    bindStormMindMapControls(merged);
    if ((preferredTab || state.stormPreferredTab) === 'map') {
        requestAnimationFrame(() => mountStormMindMapGraph(merged));
    }
    elements.stormOutput.querySelectorAll('[data-open-storm-chat]').forEach((button) => {
        button.addEventListener('click', () => {
            state.stormActiveChatPerspectiveId = button.dataset.openStormChat;
            state.stormPreferredTab = 'chat';
            renderStormReport(state.stormSession, { preferredTab: 'chat' });
        });
    });
}

async function consumeStormStream(response) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let finalResult = null;

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const part of parts) {
            const line = part.split('\n').find((l) => l.startsWith('data: '));
            if (!line) continue;
            try {
                const event = JSON.parse(line.slice(6));
                if (event.type === 'phase' || event.type === 'status') {
                    setStormProgress(event.message || `Phase ${event.phase || ''}`);
                    if (state.stormSession?.perspectives?.length) {
                        renderStormReport(state.stormSession, {
                            preferredTab: 'chat',
                            typingLabel: event.message || 'Interview in progress…',
                        });
                    }
                } else if (event.type === 'perspectives') {
                    state.stormSession = {
                        ...(state.stormSession || {}),
                        session_id: event.session_id,
                        perspectives: event.perspectives,
                        expert_discussions: state.stormSession?.expert_discussions || [],
                    };
                    if (!state.stormActiveChatPerspectiveId && event.perspectives?.[0]?.id) {
                        state.stormActiveChatPerspectiveId = event.perspectives[0].id;
                    }
                    renderStormReport(state.stormSession, { preferredTab: 'chat' });
                } else if (event.type === 'research_goal') {
                    state.stormSession = {
                        ...(state.stormSession || {}),
                        session_id: event.session_id,
                        research_goal: event.research_goal,
                    };
                } else if (event.type === 'turn') {
                    const perspectiveId = event.perspective_id || event.turn?.perspective_id;
                    if (perspectiveId) {
                        state.stormActiveChatPerspectiveId = perspectiveId;
                        const discussion = ensureStormDiscussion(perspectiveId, {
                            perspective_label: event.perspective_label,
                        });
                        discussion.turns = [...(discussion.turns || []), event.turn];
                        const typing = event.role === 'writer'
                            ? 'Subject Matter Expert is responding…'
                            : 'Curious Writer is preparing the next question…';
                        renderStormReport(state.stormSession, {
                            preferredTab: 'chat',
                            typingLabel: typing,
                        });
                    }
                } else if (event.type === 'mind_map') {
                    state.stormSession = {
                        ...(state.stormSession || {}),
                        mind_map: event.mind_map,
                        mind_map_graph: event.mind_map_graph,
                    };
                } else if (event.type === 'result') {
                    finalResult = event.output;
                } else if (event.type === 'error') {
                    throw new Error(event.message || 'STORM stream error');
                }
            } catch (err) {
                if (err instanceof SyntaxError) {
                    console.warn('Failed to parse STORM stream event:', err);
                } else {
                    throw err;
                }
            }
        }
    }
    return finalResult;
}

async function runStormPerspectiveInterview(perspectiveId) {
    const session = state.stormSession;
    if (!session?.session_id || !perspectiveId || state.stormStreaming) return;

    const maxTurns = parseInt(elements.stormMaxTurns?.value, 10) || 4;
    const maxPapers = parseInt(elements.stormMaxPapers?.value, 10);
    const retrievePapers = Boolean(elements.stormRetrievePapers?.checked) && maxPapers > 0;

    state.stormStreaming = true;
    state.stormActiveChatPerspectiveId = perspectiveId;
    state.stormPreferredTab = 'chat';
    ensureStormDiscussion(perspectiveId).turns = [];
    setStormProgress('Starting Curious Writer ↔ Subject Matter Expert interview…');
    renderStormReport(state.stormSession, {
        preferredTab: 'chat',
        typingLabel: 'Curious Writer is preparing questions…',
    });

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/storm/conversations/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: session.session_id,
                perspective_id: perspectiveId,
                max_turns: maxTurns,
                max_papers: Number.isFinite(maxPapers) ? maxPapers : 6,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let result = null;
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const parts = buffer.split('\n\n');
            buffer = parts.pop() || '';
            for (const part of parts) {
                const line = part.split('\n').find((l) => l.startsWith('data: '));
                if (!line) continue;
                const event = JSON.parse(line.slice(6));
                if (event.type === 'status') {
                    setStormProgress(event.message || 'Interviewing…');
                    renderStormReport(state.stormSession, {
                        preferredTab: 'chat',
                        typingLabel: event.message || 'Interview in progress…',
                    });
                } else if (event.type === 'turn') {
                    const discussion = ensureStormDiscussion(perspectiveId);
                    discussion.turns = [...(discussion.turns || []), event.turn];
                    renderStormReport(state.stormSession, {
                        preferredTab: 'chat',
                        typingLabel: event.role === 'writer'
                            ? 'Subject Matter Expert is responding…'
                            : 'Curious Writer is preparing the next question…',
                    });
                } else if (event.type === 'result') {
                    result = event.output;
                } else if (event.type === 'error') {
                    throw new Error(event.message || 'Interview failed');
                }
            }
        }

        if (result) {
            const discussion = ensureStormDiscussion(perspectiveId);
            discussion.conversation_id = result.conversation_id;
            discussion.turns = result.turns || discussion.turns;
            discussion.papers_used = result.papers_used || [];
        }
        setStormProgress(retrievePapers
            ? 'Interview complete — answers grounded in retrieved papers when available.'
            : 'Interview complete.');
        renderStormReport(state.stormSession, { preferredTab: 'chat' });
    } catch (err) {
        setStormProgress(err.message || 'Interview failed.');
        renderStormReport(state.stormSession, { preferredTab: 'chat' });
    } finally {
        state.stormStreaming = false;
        renderStormReport(state.stormSession, { preferredTab: 'chat' });
    }
}

async function runStormPipeline() {
    const topic = (elements.stormTopicInput?.value || '').trim();
    if (!topic) return;
    if (state.stormStreaming) return;

    const maxPerspectives = parseInt(elements.stormMaxPerspectives?.value, 10) || 7;
    const maxTurns = parseInt(elements.stormMaxTurns?.value, 10) || 4;
    const maxPapers = parseInt(elements.stormMaxPapers?.value, 10);
    const retrievePapers = Boolean(elements.stormRetrievePapers?.checked) && maxPapers > 0;

    state.stormStreaming = true;
    setLoading(elements.stormRunBtn, true, 'Running STORM…');
    setStormProgress('Starting STORM pipeline…');
    if (elements.stormOutput) elements.stormOutput.innerHTML = '';

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/storm/run/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                topic,
                max_perspectives: maxPerspectives,
                max_turns: maxTurns,
                max_papers_per_perspective: Number.isFinite(maxPapers) ? maxPapers : 6,
                retrieve_papers: retrievePapers,
                build_outline: true,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const result = await consumeStormStream(response);
        if (!result) throw new Error('STORM stream ended without a result');
        state.stormSession = result;
        setStormProgress('STORM complete.');
        state.stormPreferredTab = 'chat';
        renderStormReport(result, { preferredTab: 'chat' });
    } catch (err) {
        showError(elements.stormOutput, err.message || String(err));
        setStormProgress('STORM failed.');
    } finally {
        state.stormStreaming = false;
        setLoading(elements.stormRunBtn, false);
    }
}

async function runStormPerspectivesOnly() {
    const topic = (elements.stormTopicInput?.value || '').trim();
    if (!topic) return;
    setLoading(elements.stormPerspectivesOnlyBtn, true, 'Discovering…');
    setStormProgress('Discovering perspectives…');
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/storm/perspectives`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                topic,
                max_perspectives: parseInt(elements.stormMaxPerspectives?.value, 10) || 7,
            }),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.stormSession = { ...data, expert_discussions: [] };
        state.stormActiveChatPerspectiveId = data.perspectives?.[0]?.id || null;
        setStormProgress('Perspectives ready — open Expert Chat to interview one, or run full STORM.');
        renderStormReport(state.stormSession, { preferredTab: 'chat' });
    } catch (err) {
        showError(elements.stormOutput, err.message || String(err));
        setStormProgress('Perspective discovery failed.');
    } finally {
        setLoading(elements.stormPerspectivesOnlyBtn, false);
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
elements.stormRunBtn?.addEventListener('click', runStormPipeline);
elements.stormPerspectivesOnlyBtn?.addEventListener('click', runStormPerspectivesOnly);
elements.stormTopicInput?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) runStormPipeline();
});
elements.authorSearchBtn?.addEventListener('click', () => {
    searchAuthorPapers(elements.authorSearchInput?.value);
});
elements.authorCorpusResetBtn?.addEventListener('click', resetAuthorCorpus);
elements.authorSearchInput?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') searchAuthorPapers(e.target.value);
});
elements.blueprintBtn?.addEventListener('click', () => {
    const author = (elements.blueprintAuthorInput?.value || elements.authorSearchInput?.value || '').trim();
    createAuthorBlueprint(author);
});
elements.blueprintAuthorInput?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') createAuthorBlueprint(e.target.value);
});
elements.paperBlueprintBtn?.addEventListener('click', createPaperBlueprint);
elements.addSearchRefsBtn?.addEventListener('click', addSelectedSearchToReferences);
elements.addCorpusRefsBtn?.addEventListener('click', addSelectedCorpusToReferences);
elements.clearRefsBtn?.addEventListener('click', clearReferenceSet);
elements.referenceSetSummary?.addEventListener('click', (event) => {
    const button = event.target.closest('.reference-remove-btn');
    if (button?.dataset.paperId) {
        removeReferencePaper(button.dataset.paperId);
    }
});
elements.draftSectionSelect?.addEventListener('change', updateDraftSectionDetails);
elements.draftSectionBtn?.addEventListener('click', streamSectionDraft);
elements.reviseSectionBtn?.addEventListener('click', reviseCurrentDraft);
elements.tryQueries.forEach(btn => {
    btn.addEventListener('click', () => {
        elements.searchInput.value = btn.textContent;
        showWorkspacePanel('feature-discovery');
        searchPapers();
    });
});

showEmpty(
    elements.searchProgressContainer,
    'No search yet',
    'Enter a research question above and run the agent. Progress and papers appear here.'
);

renderReferenceSetSummary();
renderCollectionWorkspace();
updateStyleBlueprintVisibility();
loadSources();
loadLlmStatus();
bindLlmModelSelect();
bindSelectionControls();
bindSidebarUX();
applyAsideSectionVisibility();
applyCollectionSectionVisibility();
syncRightSidebarIconStates();
showWorkspacePanel('feature-discovery');
