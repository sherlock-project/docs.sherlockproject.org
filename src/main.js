// Enhancements for the static site. Every page still works without JS.
"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const escapeHTML = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const storage = {
    get(key) { try { return localStorage.getItem(key); } catch { return null; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch {} },
};

// --- Theme ---------------------------------------------------------------------
// The theme is set in <head> before the page is drawn. Without a saved choice it
// follows the system setting, also when that changes.
const root = document.documentElement;
const themeToggle = $(".theme-toggle");
const labelThemeToggle = () => themeToggle?.setAttribute("aria-label", `Switch to ${root.dataset.theme === "dark" ? "light" : "dark"} theme`);
labelThemeToggle();
themeToggle?.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    storage.set("theme", root.dataset.theme);
    labelThemeToggle();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => {
    if (storage.get("theme")) return;
    root.dataset.theme = e.matches ? "dark" : "light";
    labelThemeToggle();
});

// --- GitHub stars --------------------------------------------------------------
// The build writes the count it fetched; refresh it so it stays exact between
// builds. Cached for an hour to stay far below GitHub's API rate limit.
(async () => {
    const full = $("[data-stars]");
    if (!full) return;
    const show = (n) => {
        full.textContent = n.toLocaleString("en-US");
        const compact = $(".stars-compact");
        if (compact) compact.textContent = n >= 1000 ? `${(n / 1000).toFixed(1).replace(/\.0$/, "")}K` : String(n);
        $(".repo")?.setAttribute("aria-label", `${$(".repo-name")?.textContent} on GitHub, ${full.textContent} stars`);
    };
    try {
        const cached = JSON.parse(storage.get("gh-stars") || "null");
        if (cached && Date.now() - cached.time < 3600e3) return show(cached.count);
        const response = await fetch(`https://api.github.com/repos/${$(".repo-name").textContent.trim()}`);
        if (!response.ok) return;
        const count = (await response.json()).stargazers_count;
        if (!Number.isInteger(count)) return;
        storage.set("gh-stars", JSON.stringify({ count, time: Date.now() }));
        show(count);
    } catch {}
})();

// --- Tabs ----------------------------------------------------------------------
// <div class="tabs"> holding <div class="tab" data-title="...">
$$(".tabs").forEach((tabs, n) => {
    const panels = $$(":scope > .tab", tabs);
    const bar = document.createElement("div");
    bar.className = "tab-bar";
    bar.setAttribute("role", "tablist");

    // Only scroll the tab into view when the user changes tab: scrolling on page
    // load would move Chrome's keyboard focus starting point into the content.
    const select = (i, { focus = false, scroll = false } = {}) => {
        panels.forEach((panel, j) => (panel.hidden = i !== j));
        [...bar.children].forEach((btn, j) => {
            btn.setAttribute("aria-selected", i === j);
            btn.tabIndex = i === j ? 0 : -1;
        });
        if (focus) bar.children[i].focus();
        if (scroll) bar.children[i].scrollIntoView({ block: "nearest", inline: "nearest" });
    };

    panels.forEach((panel, i) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = panel.dataset.title;
        btn.id = `tab-${n}-${i}`;
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-controls", (panel.id ||= `tabpanel-${n}-${i}`));
        btn.addEventListener("click", () => select(i, { scroll: true }));
        panel.setAttribute("role", "tabpanel");
        panel.setAttribute("aria-labelledby", btn.id);
        bar.appendChild(btn);
    });

    // Arrow keys move between tabs, as in a native tab list
    bar.addEventListener("keydown", (e) => {
        const i = [...bar.children].indexOf(document.activeElement);
        const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: panels.length - 1 }[e.key];
        if (next === undefined) return;
        e.preventDefault();
        select((next + panels.length) % panels.length, { focus: true, scroll: true });
    });

    tabs.prepend(bar);
    tabs.classList.add("js");

    // Open the tab that holds a linked heading (from "On this page" or search)
    const fromHash = () => {
        const id = decodeURIComponent(location.hash.slice(1));
        const target = id && document.getElementById(id);
        const i = target ? panels.findIndex((panel) => panel.contains(target)) : -1;
        if (i === -1) return false;
        select(i);
        target.scrollIntoView();
        return true;
    };
    window.addEventListener("hashchange", fromHash);
    if (!fromHash()) select(0);
});

// --- Copy buttons --------------------------------------------------------------
const COPY_ICONS = `<svg class="icon icon-copy" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg><svg class="icon icon-check" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>`;

$$(".code").forEach((block) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "copy";
    btn.setAttribute("aria-label", "Copy code");
    btn.innerHTML = COPY_ICONS;
    btn.addEventListener("click", async () => {
        let text = $("pre", block).innerText.replace(/\n$/, "");
        // From a terminal session, copy only the commands, not the prompt or output
        if (block.dataset.lang === "console" && /^\$ /m.test(text)) {
            text = text.split("\n").filter((line) => line.startsWith("$ ")).map((line) => line.slice(2)).join("\n");
        }
        try {
            await navigator.clipboard.writeText(text);
            btn.classList.add("copied");
            btn.setAttribute("aria-label", "Copied");
            setTimeout(() => {
                btn.classList.remove("copied");
                btn.setAttribute("aria-label", "Copy code");
            }, 1500);
        } catch {}
    });
    block.appendChild(btn);
});

// --- Mobile navigation ---------------------------------------------------------
const menuToggle = $(".menu-toggle");
const backdrop = $(".backdrop");
// The menu starts below the top bar, which sits lower while the banner is in view
const placeNav = () => root.style.setProperty("--nav-top", `${$(".topbar").getBoundingClientRect().bottom}px`);
const setNav = (open) => {
    if (open) placeNav();
    document.body.classList.toggle("nav-open", open);
    backdrop.hidden = !open;
    menuToggle.setAttribute("aria-expanded", open);
    menuToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
};
menuToggle?.addEventListener("click", () => setNav(!document.body.classList.contains("nav-open")));
backdrop?.addEventListener("click", () => setNav(false));
$$(".sidebar a").forEach((a) => a.addEventListener("click", () => setNav(false)));
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) {
        setNav(false);
        menuToggle.focus();
    }
});
matchMedia("(min-width: 901px)").addEventListener("change", (e) => e.matches && setNav(false));

// --- Announcement banner --------------------------------------------------------
// Remembered by its data-banner name, so a new announcement shows up again
$(".banner-close")?.addEventListener("click", (e) => {
    const banner = e.currentTarget.closest(".banner");
    storage.set("dismissed-banner", banner.dataset.banner);
    banner.remove();
    if (document.body.classList.contains("nav-open")) placeNav();
});

// --- "On this page": highlight the section being read --------------------------
const tocLinks = $$(".toc a");
if (tocLinks.length) {
    const sections = tocLinks.map((a) => [a, document.getElementById(decodeURIComponent(a.hash.slice(1)))]).filter(([, h]) => h);
    const toc = $(".toc");
    let ticking = false;
    const update = () => {
        ticking = false;
        // Headings inside a closed tab are left out of the list
        let shown = 0;
        for (const [a, heading] of sections) {
            const visible = !!heading.offsetParent;
            a.parentElement.hidden = !visible;
            shown += visible;
        }
        toc.classList.toggle("is-empty", shown === 0);
        let current = null;
        for (const [a, heading] of sections) {
            if (!heading.offsetParent) continue; // inside a hidden tab
            if (heading.getBoundingClientRect().top < 140) current = a;
        }
        // At the very bottom, the last visible section is the one being read
        if (innerHeight + scrollY >= document.body.scrollHeight - 2) {
            current = [...sections].reverse().find(([, h]) => h.offsetParent)?.[0] || current;
        }
        tocLinks.forEach((a) => a.classList.toggle("active", a === current));
    };
    addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
    $$(".tab-bar button").forEach((b) => b.addEventListener("click", () => requestAnimationFrame(update)));
    update();
}

// --- Supported sites filter ----------------------------------------------------
if (document.body.classList.contains("page-sites")) {
    const list = $(".body ol");
    if (list) {
        const items = $$(":scope > li", list);
        const filter = document.createElement("div");
        filter.className = "site-filter";
        filter.innerHTML = `<input type="search" placeholder="Filter ${items.length} sites" aria-label="Filter sites" autocomplete="off" spellcheck="false"><span class="site-count" role="status"></span>`;
        list.before(filter);
        const input = $("input", filter);
        const count = $(".site-count", filter);
        const apply = () => {
            const q = input.value.trim().toLowerCase();
            let shown = 0;
            items.forEach((li) => {
                const match = !q || li.textContent.toLowerCase().includes(q);
                li.hidden = !match;
                shown += match;
            });
            count.textContent = q ? `${shown} of ${items.length}` : `${items.length} sites`;
            const url = new URL(location.href);
            q ? url.searchParams.set("q", input.value.trim()) : url.searchParams.delete("q");
            history.replaceState(null, "", url);
        };
        input.value = new URLSearchParams(location.search).get("q") || "";
        input.addEventListener("input", apply);
        apply();
    }
}

// --- Search --------------------------------------------------------------------
const dialog = $(".search-dialog");
const searchInput = $(".search-input");
const resultsList = $(".search-results");
const searchStatus = $(".search-status");
const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
if (isMac) $$(".search-shortcut").forEach((k) => (k.textContent = "⌘K"));

let searchIndex = null;
let results = [];
let selected = 0;

const loadIndex = async () => {
    if (searchIndex) return searchIndex;
    try {
        searchIndex = await (await fetch("/search.json")).json();
    } catch {
        searchStatus.textContent = "Search is unavailable right now.";
        searchIndex = [];
    }
    return searchIndex;
};

const openSearch = async () => {
    if (!dialog || dialog.open) return;
    dialog.showModal();
    searchInput.select();
    await loadIndex();
    runSearch();
};

const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const snippet = (text, terms) => {
    const lower = text.toLowerCase();
    // Where a term first appears, preferring the start of a word
    const find = (t) => {
        const m = new RegExp(`(^|[^a-z0-9])(${escapeRegExp(t)})`).exec(lower);
        return m ? m.index + m[1].length : lower.indexOf(t);
    };
    const at = Math.min(...terms.map(find).filter((i) => i >= 0));
    if (!Number.isFinite(at)) return escapeHTML(text.slice(0, 120));
    const start = Math.max(0, at - 40);
    let out = escapeHTML((start > 0 ? "…" : "") + text.slice(start, at + 100));
    for (const t of terms) out = out.replace(new RegExp(`(${escapeRegExp(escapeHTML(t))})`, "gi"), "<mark>$1</mark>");
    return out;
};

const runSearch = () => {
    const query = searchInput.value.trim();
    const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
    results = [];
    if (terms.length && searchIndex) {
        for (const page of searchIndex) {
            for (const section of page.sections) {
                const title = page.title.toLowerCase();
                const heading = section.heading.toLowerCase();
                const text = section.text.toLowerCase();
                if (!terms.every((t) => title.includes(t) || heading.includes(t) || text.includes(t))) continue;
                let score = 0;
                for (const t of terms) {
                    // Matches at the start of a word count far more than inside one
                    const wordStart = new RegExp(`(^|[^a-z0-9])${escapeRegExp(t)}`);
                    if (wordStart.test(title)) score += 12;
                    else if (wordStart.test(heading)) score += 8;
                    else if (wordStart.test(text)) score += 4;
                    else score += title.includes(t) ? 2 : heading.includes(t) ? 1 : 0.5;
                }
                if (!section.id) score += 0.5; // prefer the page itself over its sections
                // A site name searched for leads to the filtered list of sites
                const url = page.url === "/sites" && !section.id ? `/sites?q=${encodeURIComponent(query)}` : page.url + (section.id ? `#${section.id}` : "");
                results.push({ page, section, score, url, terms });
            }
        }
        results.sort((a, b) => b.score - a.score);
        results = results.slice(0, 12);
    }
    selected = 0;
    renderResults(query);
};

const renderResults = (query) => {
    resultsList.innerHTML = results.map((r, i) => `
        <li role="option" id="search-result-${i}" aria-selected="${i === selected}">
            <a href="${escapeHTML(r.url)}" tabindex="-1">
                <span class="result-path">${escapeHTML([r.page.group, r.section.heading ? r.page.title : ""].filter(Boolean).join(" › "))}</span>
                <span class="result-title">${escapeHTML(r.section.heading || r.page.title)}</span>
                <span class="result-snippet">${snippet(r.section.text, r.terms)}</span>
            </a>
        </li>`).join("");
    searchInput.setAttribute("aria-activedescendant", results.length ? `search-result-${selected}` : "");
    searchStatus.textContent = !query ? "Type to search the documentation" : results.length ? "" : `No results for “${query}”`;
};

const moveSelection = (delta) => {
    if (!results.length) return;
    selected = (selected + delta + results.length) % results.length;
    $$("li", resultsList).forEach((li, i) => li.setAttribute("aria-selected", i === selected));
    searchInput.setAttribute("aria-activedescendant", `search-result-${selected}`);
    $(`#search-result-${selected}`)?.scrollIntoView({ block: "nearest" });
};

if (dialog) {
    $$(".search-button").forEach((b) => b.addEventListener("click", openSearch));
    searchInput.addEventListener("input", runSearch);
    searchInput.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown") { e.preventDefault(); moveSelection(1); }
        else if (e.key === "ArrowUp") { e.preventDefault(); moveSelection(-1); }
        else if (e.key === "Enter" && results[selected]) { e.preventDefault(); $(`#search-result-${selected} a`).click(); }
        // A search field clears itself on the first Escape; close right away instead
        else if (e.key === "Escape") { e.preventDefault(); dialog.close(); }
    });
    resultsList.addEventListener("mousemove", (e) => {
        const li = e.target.closest("li");
        const i = $$("li", resultsList).indexOf(li);
        if (i >= 0 && i !== selected) moveSelection(i - selected);
    });
    resultsList.addEventListener("click", (e) => { if (e.target.closest("a")) dialog.close(); });
    // A click on the backdrop lands on the dialog element itself
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });

    document.addEventListener("keydown", (e) => {
        const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable;
        if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !typing)) {
            e.preventDefault();
            openSearch();
        }
    });
}
