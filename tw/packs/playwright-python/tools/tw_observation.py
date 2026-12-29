"""Sync Playwright observer for DOM membership of a stable test attribute."""

from contextlib import contextmanager
from uuid import uuid4


@contextmanager
def watch_test_id(page, value, attribute="data-testid"):
    """Record even short-lived insertions. This does not measure CSS visibility."""
    token = "__tw_" + uuid4().hex
    # Native locators only see the current DOM. A mutation log retains removed nodes.
    page.evaluate("""({token, attr, value}) => {
        const matches = node => node.nodeType === 1 && (
            node.getAttribute(attr) === value ||
            [...node.querySelectorAll('[' + CSS.escape(attr) + ']')].some(
                child => child.getAttribute(attr) === value));
        const state = {seen: matches(document.documentElement)};
        const capture = changes => {
            for (const change of changes) {
                if (change.type === 'attributes') {
                    state.seen ||= change.oldValue === value || matches(change.target);
                } else {
                    state.seen ||= [...change.addedNodes, ...change.removedNodes].some(matches);
                }
            }
        };
        const observer = new MutationObserver(capture);
        observer.observe(document, {childList: true, subtree: true, attributes: true,
                                    attributeFilter: [attr], attributeOldValue: true});
        window[token] = {read() {capture(observer.takeRecords()); return state.seen;},
                         close() {observer.disconnect(); delete window[token];}};
    }""", dict(token=token, attr=attribute, value=value))
    try:
        yield lambda: page.evaluate("token => window[token].read()", token)
    finally:
        page.evaluate("token => window[token]?.close()", token)
