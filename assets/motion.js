// Only this static, local script is executable. Dataset and recommendation markup
// continues to use Streamlit's default sanitization.
(() => {
  if (window.cleanIQMotion) return;
  window.cleanIQMotion = true;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const seen = new WeakMap();
  function count(el) {
    const {start, target} = el.dataset;
    const state = start + "/" + target;
    if (seen.get(el) === state) return;
    seen.set(el, state);
    el.removeAttribute("data-reading");
    if (start === target || reduced.matches) return;
    const number = s => Number(s.replace(/[,%]/g, ""));
    const from = number(start), to = number(target);
    if (from === to) return;
    const digits = (target.replace("%", "").split(".")[1] || "").length;
    const format = new Intl.NumberFormat("en-US", {
      useGrouping: target.includes(","), minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
    const begin = performance.now();
    function frame(now) {
      if (!el.isConnected || seen.get(el) !== state) return;
      const t = Math.min(1, Math.max(0, (now - begin) / 720));
      if (t === 1 || reduced.matches) { el.removeAttribute("data-reading"); return; }
      const v = from + (to - from) * (1 - (1-t)**3);
      el.dataset.reading = format.format(Number(v.toFixed(digits)) || 0) + (target.endsWith("%") ? "%" : "");
      requestAnimationFrame(frame);
    }
    frame(begin);
  }
  const scan = node => {
    if (node.nodeType !== 1) return;
    if (node.matches(".motion-number")) count(node);
    node.querySelectorAll(".motion-number").forEach(count);
  };
  new MutationObserver(records => {
    for (const record of records) {
      if (record.type === "attributes") count(record.target);
      else record.addedNodes.forEach(scan);
    }
  }).observe(document.body, {subtree:true, childList:true, attributes:true, attributeFilter:["data-start","data-target"]});
  // Feedback starts at activation, without deferring the native Streamlit action.
  document.addEventListener("click", event => {
    const button = event.target.closest("button");
    const card = button?.closest('[class*="st-key-proposal_"]');
    if (!card || reduced.matches || button.disabled) return;
    const dismiss = button.textContent.trim() === "Dismiss";
    if (!dismiss && button.textContent.trim() !== "Add to plan") return;
    card.animate(dismiss
      ? [{opacity:1, translate:"0 0"}, {opacity:.45, translate:"4px 0"}]
      : [{boxShadow:"inset 2px 0 #a78bfa"}, {boxShadow:"inset 0 0 transparent"}],
      {duration:220, easing:"ease-out"});
  }, true);
  scan(document.body);
})();
