import { escapeHtml, formatTime } from "./utils.js";

export function renderLiveComments(job) {
  const liveCommentsEl = document.querySelector("#live-comments");
  const liveCommentCount = document.querySelector("#live-comment-count");
  const comments = job?.live_comments || [];

  liveCommentCount.textContent = `${comments.length} komentar`;
  if (!comments.length) {
    liveCommentsEl.innerHTML = '<div class="empty">Belum ada komentar live.</div>';
    return;
  }

  liveCommentsEl.innerHTML = comments.slice().reverse().map(renderCommentItem).join("");
}

function renderCommentItem(entry) {
  const comment = entry.comment || {};
  const author = comment.author_unique_id || comment.author_nickname || "unknown";
  const nickname = comment.author_nickname && comment.author_nickname !== author ? ` - ${comment.author_nickname}` : "";
  const source = entry.source ? `source: ${entry.source}` : "";
  return `
    <article class="comment-item">
      <div class="comment-head">
        <span><span class="comment-author">@${escapeHtml(author)}</span>${escapeHtml(nickname)}</span>
        <span>${escapeHtml(formatTime(entry.timestamp))}</span>
      </div>
      <div class="comment-text">${escapeHtml(comment.text || "")}</div>
      <div class="muted">${escapeHtml(source)}</div>
    </article>
  `;
}
