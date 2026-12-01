import { marked } from "marked";

marked.setOptions({ gfm: true, breaks: false });

const escapeHtml = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export function renderAnswer(md, citedNumbers) {
  const html = marked.parse(escapeHtml(md || ""));
  return html.replace(/\[(\d+)\]/g, (m, n) =>
    citedNumbers.has(Number(n))
      ? `<button type="button" class="cite" data-n="${n}" aria-label="Show source ${n}">${n}</button>`
      : m);
}
