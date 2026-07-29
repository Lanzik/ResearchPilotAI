const API_BASE_URL = 'http://localhost:8002';
const PAPERS_PER_PAGE = 5;

const state = {
    currentSearchResults: [],
    lastAgenticSearch: null,
    streaming: false,
    papersPage: 1,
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
    authorSearchInput: document.getElementById('authorSearchInput'),
    authorSearchBtn: document.getElementById('authorSearchBtn'),
    authorSearchResults: document.getElementById('authorSearchResults'),
    authorCorpusResults: document.getElementById('authorCorpusResults'),
    blueprintAuthorInput: document.getElementById('blueprintAuthorInput'),
    blueprintBtn: document.getElementById('blueprintBtn'),
    blueprintCorpusSummary: document.getElementById('blueprintCorpusSummary'),
    referenceSetSummary: document.getElementById('referenceSetSummary'),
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
    featureToggles: document.querySelectorAll('.feature-toggle'),
    searchProgressContainer: document.getElementById('searchProgressContainer'),
    papersListContainer: document.getElementById('papersListContainer'),
    collectionWorkspace: document.getElementById('collectionWorkspace'),
    collectionTabsBar: document.getElementById('collectionTabsBar'),
    collectionTabContent: document.getElementById('collectionTabContent'),
    selectionDock: document.getElementById('selectionDock'),
    dockSelectedCount: document.getElementById('dockSelectedCount'),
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

async function searchAuthorPapers(authorName) {
    const author = String(authorName || '').trim();
    if (!author) return;
    if (elements.authorSearchInput) {
        elements.authorSearchInput.value = author;
    }
    if (elements.blueprintAuthorInput) {
        elements.blueprintAuthorInput.value = author;
    }

    setLoading(elements.authorSearchBtn, true, 'Searching…');
    state.selectedAuthor = null;
    state.authorCorpusPapers = [];
    state.selectedCorpusPaperIds = new Set();
    state.authorSearchResults = [];
    renderAuthorSearchResults();
    renderAuthorCorpus();
    updateBlueprintCorpusSummary();
    state.streaming = false;
    state.papersPage = 1;
    state.selectedPaperKeys = new Set();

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
        updateSelectionUI();
    }
}

function renderAuthorSearchResults() {
    if (!elements.authorSearchResults) return;
    if (!state.authorSearchResults.length) {
        elements.authorSearchResults.innerHTML = '';
        return;
    }
    elements.authorSearchResults.innerHTML = `
        <div class="rounded-xl border border-slate-200 p-4 bg-slate-50">
            <p class="text-sm font-medium text-slate-800 mb-3">Choose the matching author</p>
            <div class="space-y-2">
                ${state.authorSearchResults.map(author => `
                    <button
                        type="button"
                        class="author-result-btn w-full text-left rounded-lg border border-slate-200 bg-white p-3 hover:border-indigo-300 hover:bg-indigo-50 transition"
                        data-author-id="${escapeHtml(author.author_id)}"
                        data-author-name="${escapeHtml(author.display_name)}"
                    >
                        <div class="flex items-center justify-between gap-3">
                            <div>
                                <p class="text-sm font-semibold text-slate-900">${escapeHtml(author.display_name)}</p>
                                <p class="text-xs text-slate-500">${escapeHtml(author.institution || 'Institution unavailable')} · ${formatSourceName(author.source)} · ${author.paper_count || 0} papers</p>
                            </div>
                            <span class="text-xs text-indigo-600 font-medium">Load corpus</span>
                        </div>
                    </button>
                `).join('')}
            </div>
        </div>
    `;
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
        state.currentSearchResults = state.authorCorpusPapers.map(paper => ({
            ...paper,
            source: paper.source,
            metadata: { citation_count: paper.citation_count, ...(paper.metadata || {}) },
        }));
        state.lastAgenticSearch = {
            query: `Author corpus: ${authorName}`,
            planned_queries: [],
            total_papers: state.currentSearchResults.length,
            search_log: [],
            follow_up_queries: [],
            papers: state.currentSearchResults,
            statusMessage: null,
        };
        renderSearchResults();
    } catch (err) {
        if (elements.authorCorpusResults) {
            showError(elements.authorCorpusResults, err.message || 'Failed to load author corpus.');
        }
        return;
    }
    renderAuthorCorpus();
    updateBlueprintCorpusSummary();
}

function renderAuthorCorpus(isLoading = false) {
    if (!elements.authorCorpusResults) return;
    if (isLoading) {
        elements.authorCorpusResults.innerHTML = '<p class="text-sm text-indigo-600">Loading author corpus…</p>';
        return;
    }
    if (!state.selectedAuthor || !state.authorCorpusPapers.length) {
        elements.authorCorpusResults.innerHTML = '';
        return;
    }
    elements.authorCorpusResults.innerHTML = `
        <div class="rounded-xl border border-slate-200 p-4">
            <div class="flex flex-wrap items-center justify-between gap-3 mb-3">
                <div>
                    <p class="text-sm font-semibold text-slate-900">${escapeHtml(state.selectedAuthor.display_name)}</p>
                    <p class="text-xs text-slate-500">${state.authorCorpusPapers.length} papers loaded · select papers for style learning</p>
                </div>
                <button type="button" id="selectTopCorpusBtn" class="text-sm text-indigo-600 hover:text-indigo-700">Select top 8</button>
            </div>
            <div class="space-y-2 max-h-96 overflow-y-auto">
                ${state.authorCorpusPapers.map(paper => `
                    <label class="flex items-start gap-3 rounded-lg border border-slate-200 bg-white p-3">
                        <input
                            type="checkbox"
                            class="corpus-paper-checkbox mt-1 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                            data-paper-id="${escapeHtml(paper.paper_id)}"
                            ${state.selectedCorpusPaperIds.has(paper.paper_id) ? 'checked' : ''}
                        >
                        <div class="min-w-0">
                            <p class="text-sm font-medium text-slate-900">${escapeHtml(paper.title)}</p>
                            <p class="text-xs text-slate-500">${paper.year || 'Unknown year'} · ${paper.citation_count || 0} citations</p>
                            <p class="text-xs text-slate-500 mt-1">${escapeHtml(truncate(paper.abstract || '', 180))}</p>
                        </div>
                    </label>
                `).join('')}
            </div>
        </div>
    `;
}

function updateBlueprintCorpusSummary() {
    if (!elements.blueprintCorpusSummary) return;
    if (!state.selectedAuthor || !state.authorCorpusPapers.length) {
        elements.blueprintCorpusSummary.innerHTML = '<p class="text-xs text-slate-500">Search and load an author corpus to build a style blueprint.</p>';
        return;
    }
    elements.blueprintCorpusSummary.innerHTML = `
        <div class="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2">
            <p class="text-sm text-slate-700">
                <span class="font-medium">${escapeHtml(state.selectedAuthor.display_name)}</span> ·
                ${state.selectedCorpusPaperIds.size} selected / ${state.authorCorpusPapers.length} loaded for blueprint analysis
            </p>
        </div>
    `;
}

function renderReferenceSetSummary(referencePapers = []) {
    if (!elements.referenceSetSummary) return;
    if (!referencePapers.length) {
        elements.referenceSetSummary.innerHTML = '<p class="text-xs text-slate-500">No reference set has been attached yet.</p>';
        return;
    }
    elements.referenceSetSummary.innerHTML = `
        <div class="rounded-lg bg-indigo-50 border border-indigo-100 px-3 py-2">
            <p class="text-sm font-medium text-indigo-900 mb-1">Reference set</p>
            <p class="text-xs text-indigo-700 mb-2">${referencePapers.length} papers are available to the writer agent for citation.</p>
            <div class="flex flex-wrap gap-1.5">
                ${referencePapers.slice(0, 8).map((paper, index) => `
                    <span class="px-2 py-1 rounded-md bg-white border border-indigo-100 text-slate-700 text-xs">[${index + 1}] ${escapeHtml(truncate(paper.title, 48))}</span>
                `).join('')}
                ${referencePapers.length > 8 ? `<span class="text-xs text-indigo-700">+${referencePapers.length - 8} more</span>` : ''}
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
        .map(item => `<span class="px-2 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs">${escapeHtml(item)}</span>`)
        .join('');

    elements.blueprintOutput.innerHTML = `
        <div class="rounded-xl border border-slate-200 p-4 bg-slate-50">
            <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Author</p>
            <p class="text-sm font-semibold text-slate-900 mb-3">${escapeHtml(data.author_name || '')} · ${(data.paper_ids || []).length || data.total_papers || 0} papers analyzed</p>

            <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Tone</p>
            <p class="text-sm text-slate-700 mb-3">${escapeHtml(blueprint.tone || blueprint.voice_profile || 'No profile generated.')}</p>

            <div class="grid md:grid-cols-2 gap-4">
                <div>
                    <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Section Blueprint</p>
                    <ol class="list-decimal list-inside space-y-1 text-sm">${sectionList || '<li class="text-slate-500">No sections generated.</li>'}</ol>
                </div>
                <div>
                    <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Contribution Framing</p>
                    <p class="text-sm text-slate-700 mb-2">${escapeHtml(blueprint.contribution_framing || 'No framing notes generated.')}</p>
                    <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Citation Style</p>
                    <p class="text-sm text-slate-700">${escapeHtml(blueprint.citation_style_notes || 'No citation notes generated.')}</p>
                </div>
            </div>

            <div class="mt-3">
                <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Recurring Keywords</p>
                <div class="flex flex-wrap gap-1.5">${keywordList || '<span class="text-sm text-slate-500">No keywords extracted.</span>'}</div>
            </div>
            <div class="mt-3">
                <p class="text-xs uppercase tracking-wide text-slate-500 mb-1">Sample Phrases</p>
                <div class="flex flex-wrap gap-1.5">${(blueprint.sample_phrases || []).map(item => `<span class="px-2 py-1 rounded-md bg-white border border-slate-200 text-slate-700 text-xs">${escapeHtml(item)}</span>`).join('') || '<span class="text-sm text-slate-500">No sample phrases extracted.</span>'}</div>
            </div>
        </div>
    `;
}

async function createAuthorBlueprint(authorName) {
    const author = String(authorName || '').trim();
    if (!author || !elements.blueprintOutput) return;
    setLoading(elements.blueprintBtn, true, 'Creating…');
    elements.blueprintOutput.innerHTML = '<p class="text-sm text-indigo-600">Building author blueprint…</p>';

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
        renderReferenceSetSummary(data.reference_papers || []);
    } catch (err) {
        elements.blueprintOutput.innerHTML = `<p class="text-sm text-red-600">${escapeHtml(err.message || 'Blueprint generation failed.')}</p>`;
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
        reference_papers: state.styleBlueprint.reference_papers || [],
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
                reference_papers: state.styleBlueprint?.reference_papers || [],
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
            <p class="text-xs text-slate-500 mb-3">${(blueprint.reference_papers || []).length} reference papers attached to this draft</p>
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
    renderReferenceSetSummary(blueprint.reference_papers || []);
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
        };
        if (draftResult?.references?.length) {
            renderDraftReferences(draftResult);
        } else {
            renderDraftReferencesFromEditor(draftResult?.metadata);
        }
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

function renderDraftReferencesFromEditor(metadata = null) {
    if (!state.paperBlueprint || !elements.draftEditor) return;
    const selectedReferences = state.latestDraft?.metadata?.selected_reference_ids?.length
        ? (state.paperBlueprint.reference_papers || []).filter(ref =>
            state.latestDraft.metadata.selected_reference_ids.includes(ref.paper_id)
        )
        : (state.paperBlueprint.reference_papers || []);
    const citedNumbers = Array.from(
        new Set(
            (elements.draftEditor.value.match(/\[(\d+)\]/g) || [])
                .map(item => parseInt(item.replace(/\[|\]/g, ''), 10))
                .filter(Number.isFinite)
        )
    ).sort((a, b) => a - b);
    const citedReferences = citedNumbers.map(number => selectedReferences[number - 1]).filter(Boolean);
    renderDraftReferences({
        citations: citedReferences.map(ref => ref.paper_id),
        references: citedReferences,
        metadata: metadata || state.latestDraft?.metadata || null,
    });
}

function renderDraftReferences(draft) {
    const references = draft?.references || [];
    const metadata = draft?.metadata || null;
    if (elements.draftCitationsSummary) {
        const selectedCount = metadata?.selected_reference_count;
        const totalCount = metadata?.total_reference_count;
        const poolLine = selectedCount && totalCount
            ? `Using ${selectedCount} section-relevant references from a corpus of ${totalCount}. `
            : '';
        elements.draftCitationsSummary.textContent = references.length
            ? `${poolLine}${references.length} references cited in this section`
            : poolLine
                ? `${poolLine}No inline citations detected yet`
                : 'No inline citations detected yet';
    }
    if (!elements.draftReferencesPanel) return;
    if (!references.length) {
        elements.draftReferencesPanel.innerHTML = '<p class="text-slate-500">References used in the current draft will appear here.</p>';
        return;
    }
    elements.draftReferencesPanel.innerHTML = `
        <p class="text-sm font-semibold text-slate-900 mb-2">References</p>
        <div class="space-y-2">
            ${references.map((paper, index) => `
                <div class="rounded-lg border border-slate-200 bg-white p-3">
                    <p class="text-sm font-medium text-slate-900">[${index + 1}] ${escapeHtml(paper.title || 'Untitled')}</p>
                    <p class="text-xs text-slate-500">${escapeHtml((paper.authors || []).join(', ') || 'Unknown authors')} · ${paper.year || 'n.d.'}</p>
                    ${paper.url ? `<a href="${paper.url}" target="_blank" rel="noopener noreferrer" class="text-xs text-indigo-600 hover:text-indigo-700">Open source</a>` : ''}
                </div>
            `).join('')}
        </div>
    `;
}

function bindSidebarUX() {
    const featureAliases = {
        'feature-results': ['feature-results', 'feature-paper-list'],
    };

    elements.sidebarNavButtons.forEach(button => {
        button.addEventListener('click', () => {
            const target = button.dataset.navTarget;
            const section = document.getElementById(target);
            if (section) {
                section.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
            elements.sidebarNavButtons.forEach(btn => {
                btn.classList.remove('bg-indigo-50', 'text-indigo-700');
                btn.classList.add('text-slate-600');
            });
            button.classList.add('bg-indigo-50', 'text-indigo-700');
            button.classList.remove('text-slate-600');
        });
    });

    elements.featureToggles.forEach(toggle => {
        toggle.addEventListener('change', () => {
            const target = toggle.dataset.featureTarget;
            const ids = featureAliases[target] || [target];
            ids.forEach(id => {
                const section = document.getElementById(id);
                if (!section) return;
                section.classList.toggle('hidden', !toggle.checked);
            });
        });
    });
}

function initStreamingSearchState(query) {
    state.streaming = true;
    state.currentSearchResults = [];
    state.papersPage = 1;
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
            <p id="papersCount" class="text-sm text-slate-600 mb-2"></p>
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

    const summaryLine = document.getElementById('agentSummaryLine');
    const status = document.getElementById('agentStatus');
    const plannedSection = document.getElementById('plannedQueriesSection');
    const plannedList = document.getElementById('plannedQueriesList');
    const searchLogSection = document.getElementById('searchLogSection');
    const searchLogList = document.getElementById('searchLogList');
    const followUpSection = document.getElementById('followUpQueriesSection');
    const followUpList = document.getElementById('followUpQueriesList');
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
    state.currentSearchResults.forEach(paper => state.selectedPaperKeys.add(getPaperKey(paper)));
    document.querySelectorAll('.paper-select').forEach(cb => { cb.checked = true; });
    updateSelectionUI();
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
    const papersCount = document.getElementById('papersCount');
    if (papersCount && totalPages > 1) {
        const total = state.currentSearchResults.length;
        const start = (state.papersPage - 1) * PAPERS_PER_PAGE + 1;
        const end = Math.min(state.papersPage * PAPERS_PER_PAGE, total);
        papersCount.textContent = `${total} papers found · showing ${start}–${end}`;
    }
    document.getElementById('papersGrid')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

async function consumeSimpleStream(response, onChunk) {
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
            const line = part.split('\n').find(l => l.startsWith('data: '));
            if (!line) continue;
            try {
                const event = JSON.parse(line.slice(6));
                if (event.type === 'chunk') onChunk(event.chunk || '');
                if (event.type === 'result') result = event.draft || null;
            } catch (err) {
                console.warn('Stream parse error:', err);
            }
        }
    }
    return result;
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
            <div class="bg-white rounded-xl border border-slate-200 p-6">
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

            <div class="bg-white rounded-xl border border-slate-200 p-6">
                <h3 class="text-lg font-semibold text-slate-900 mb-2">Synthesis</h3>
                <p class="text-sm text-slate-500 mb-4">Request a summary of the selected papers when you are ready.</p>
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

            <div class="bg-white rounded-xl border border-slate-200 p-6">
                <h3 class="text-lg font-semibold text-slate-900 mb-4">Chat about these papers</h3>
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

    if (!state.collectionTabs.length) {
        elements.collectionWorkspace.classList.add('hidden');
        elements.collectionTabsBar.innerHTML = '';
        elements.collectionTabContent.innerHTML = '';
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
            synthesis: '',
            synthesisFocus: '',
            synthesisLoading: false,
            chatHistory: [],
        };

        state.collectionTabs.push(tab);
        state.activeCollectionTabId = tabId;
        clearSelectedPapers();

        renderCollectionWorkspace();
        elements.collectionWorkspace?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        await loadCollectionMetadata(tab);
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
    elements.papersListContainer.addEventListener('click', (event) => {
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
elements.authorSearchBtn?.addEventListener('click', () => {
    searchAuthorPapers(elements.authorSearchInput?.value);
});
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
elements.draftSectionSelect?.addEventListener('change', updateDraftSectionDetails);
elements.draftSectionBtn?.addEventListener('click', streamSectionDraft);
elements.reviseSectionBtn?.addEventListener('click', reviseCurrentDraft);
elements.tryQueries.forEach(btn => {
    btn.addEventListener('click', () => {
        elements.searchInput.value = btn.textContent;
        searchPapers();
    });
});

showEmpty(
    elements.searchProgressContainer,
    'Ask a research question',
    'The agent will plan search queries and find relevant papers. Select papers to open a collection tab.'
);

loadSources();
loadLlmStatus();
bindSelectionControls();
bindSidebarUX();
