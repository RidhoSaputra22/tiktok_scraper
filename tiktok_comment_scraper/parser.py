"""Comment extraction from TikTok JSON payloads and rendered HTML.

TikTok's web payload shape can change. This parser is intentionally defensive:
it searches for comment-like dictionaries in API responses and comment-like DOM
nodes in rendered HTML instead of relying on only one exact response schema.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

from .schemas import Comment, unix_to_iso

COMMENT_LIST_URL_HINTS = (
    "/api/comment/list/",
    "/api/comment/list/reply/",
    "comment/list",
    "comment/list/reply",
)

COMMENT_KEYS = {"cid", "comment_id", "text"}
USER_KEYS = {"user", "author"}

COMMENT_ITEM_CLASS_HINTS = (
    "DivCommentItemWrapper",
    "CommentItemWrapper",
)
COMMENT_CONTENT_CLASS_HINTS = (
    "DivCommentContentContainer",
    "CommentContentContainer",
)
COMMENT_OBJECT_CLASS_HINTS = (
    "DivCommentObjectWrapper",
    "CommentObjectWrapper",
)
COMMENT_TEXT_CLASS_HINTS = (
    "DivCommentText",
    "CommentText",
)
AUTHOR_CLASS_HINTS = (
    "StyledUserLinkName",
    "UserLinkName",
    "CommentUserName",
)
LIKE_COUNT_CLASS_HINTS = (
    "CommentLikeCount",
    "SpanCount",
)
VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


def is_comment_response_url(url: str) -> bool:
    """Return True for URLs that probably contain TikTok comment data."""
    lower_url = url.lower()
    return any(hint in lower_url for hint in COMMENT_LIST_URL_HINTS)


@dataclass(slots=True)
class _HtmlNode:
    tag: str
    attrs: dict[str, str]
    parent: _HtmlNode | None = None
    children: list[_HtmlNode | str] = field(default_factory=list)


class _RenderedHtmlParser(HTMLParser):
    """Small HTML tree builder for already-rendered comment markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _HtmlNode("document", {})
        self._stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        node = _HtmlNode(tag=tag, attrs={key.lower(): value or "" for key, value in attrs}, parent=self._stack[-1])
        self._stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _HtmlNode(
            tag=tag.lower(),
            attrs={key.lower(): value or "" for key, value in attrs},
            parent=self._stack[-1],
        )
        self._stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self._stack) - 1, 0, -1):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data.strip():
            self._stack[-1].children.append(data)


def _walk_dicts(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_dicts(item)


def _looks_like_comment(obj: dict[str, Any]) -> bool:
    has_id = any(key in obj for key in ("cid", "comment_id", "id"))
    has_text = isinstance(obj.get("text"), str) or isinstance(obj.get("comment_text"), str)
    has_user = any(key in obj for key in USER_KEYS) or any(k in obj for k in ("user_id", "uid", "unique_id"))
    return has_id and has_text and has_user


def _first_dict(*values: Any) -> dict[str, Any]:
    for value in values:
        if isinstance(value, dict):
            return value
    return {}


def normalize_comment(raw: dict[str, Any], video_url: str, fallback_video_id: str | None = None) -> Comment:
    """Normalize one TikTok comment-like dict."""
    user = _first_dict(raw.get("user"), raw.get("author"), raw.get("user_info"))

    comment_id = raw.get("cid") or raw.get("comment_id") or raw.get("id")
    parent_id = raw.get("reply_id") or raw.get("parent_comment_id") or raw.get("parent_id")
    video_id = raw.get("aweme_id") or raw.get("video_id") or fallback_video_id
    text = raw.get("text") or raw.get("comment_text") or raw.get("content") or ""

    like_count = raw.get("digg_count")
    if like_count is None:
        like_count = raw.get("like_count") or raw.get("likes")

    reply_count = raw.get("reply_comment_total")
    if reply_count is None:
        reply_count = raw.get("reply_count") or raw.get("replies_count")

    create_time = raw.get("create_time") or raw.get("created_at") or raw.get("timestamp")

    author_unique_id = user.get("unique_id") or user.get("sec_uid") or raw.get("unique_id")
    author_nickname = user.get("nickname") or user.get("display_name") or raw.get("nickname")
    author_id = user.get("uid") or user.get("id") or raw.get("user_id") or raw.get("uid")

    return Comment(
        video_url=video_url,
        video_id=str(video_id) if video_id else None,
        comment_id=str(comment_id) if comment_id else None,
        parent_comment_id=str(parent_id) if parent_id else None,
        text=str(text).strip(),
        author_unique_id=str(author_unique_id) if author_unique_id else None,
        author_nickname=str(author_nickname) if author_nickname else None,
        author_id=str(author_id) if author_id else None,
        like_count=_safe_int(like_count),
        reply_count=_safe_int(reply_count),
        create_time=unix_to_iso(create_time),
        is_reply=bool(parent_id),
        raw=raw,
    )


def extract_comments(payload: Any, video_url: str, fallback_video_id: str | None = None) -> list[Comment]:
    """Extract normalized comments from an arbitrary JSON payload."""
    comments: list[Comment] = []
    seen: set[str] = set()

    for obj in _walk_dicts(payload):
        if not _looks_like_comment(obj):
            continue
        comment = normalize_comment(obj, video_url=video_url, fallback_video_id=fallback_video_id)
        key = comment.comment_id or f"{comment.author_unique_id}:{comment.text[:80]}"
        if key in seen:
            continue
        seen.add(key)
        comments.append(comment)

    return comments


def extract_comments_from_rendered_html(
    html: str,
    video_url: str,
    fallback_video_id: str | None = None,
) -> list[Comment]:
    """Extract normalized comments from TikTok's already-rendered page HTML."""
    parser = _RenderedHtmlParser()
    parser.feed(html)

    comments: list[Comment] = []
    seen: set[str] = set()
    for node in _comment_candidate_nodes(parser.root):
        comment = _comment_from_html_node(node, video_url=video_url, fallback_video_id=fallback_video_id)
        if comment is None:
            continue
        key = comment.comment_id or f"{comment.author_unique_id}:{comment.text[:80]}:{comment.is_reply}"
        if key in seen:
            continue
        seen.add(key)
        comments.append(comment)
    return comments


def _comment_from_html_node(
    node: _HtmlNode,
    video_url: str,
    fallback_video_id: str | None,
) -> Comment | None:
    content_node = _first_descendant_with_class(node, COMMENT_CONTENT_CLASS_HINTS) or node
    author_unique_id, author_nickname, author_href = _extract_html_author(content_node)
    if not author_unique_id:
        author_unique_id, author_nickname, author_href = _extract_html_author(node)

    text = _extract_html_comment_text(content_node, author_nickname)
    if not text:
        text = _extract_html_comment_text(node, author_nickname)
    if not text:
        return None

    comment_id = _extract_html_comment_id(node)
    is_reply = _is_reply_comment_node(node)
    return Comment(
        video_url=video_url,
        video_id=fallback_video_id,
        comment_id=comment_id,
        parent_comment_id=None,
        text=text,
        author_unique_id=author_unique_id,
        author_nickname=author_nickname,
        author_id=None,
        like_count=_extract_html_like_count(node),
        reply_count=_extract_html_reply_count(node),
        create_time=_extract_html_create_time(content_node),
        is_reply=is_reply,
        raw={
            "source": "rendered_html",
            "author_href": author_href,
            "html": _node_outer_html(node),
        },
    )


def _comment_candidate_nodes(root: _HtmlNode) -> list[_HtmlNode]:
    nodes = list(_iter_nodes(root))
    for hints in (COMMENT_ITEM_CLASS_HINTS, COMMENT_CONTENT_CLASS_HINTS, COMMENT_OBJECT_CLASS_HINTS):
        candidates = [node for node in nodes if _node_has_class_fragment(node, hints)]
        if candidates:
            return candidates
    return []


def _extract_html_author(node: _HtmlNode) -> tuple[str | None, str | None, str | None]:
    links = [
        child
        for child in _iter_nodes(node)
        if child.tag == "a" and _unique_id_from_href(child.attrs.get("href", "")) is not None
    ]
    if not links:
        username_node = _first_descendant_with_attr_fragment(node, "data-e2e", ("comment-username",))
        username = _node_text(username_node) if username_node is not None else None
        return None, username, None

    selected = links[0]
    for link in links:
        if _node_text(link):
            selected = link
            break

    href = selected.attrs.get("href", "")
    unique_id = _unique_id_from_href(href)
    nickname = _clean_text(_node_text(selected)) or None
    if nickname is None:
        username_node = _first_descendant_with_class(node, AUTHOR_CLASS_HINTS) or _first_descendant_with_attr_fragment(
            node,
            "data-e2e",
            ("comment-username",),
        )
        nickname = _node_text(username_node) if username_node is not None else None
    return unique_id, nickname, href or None


def _extract_html_comment_text(node: _HtmlNode, author_nickname: str | None) -> str:
    preferred = [
        child
        for child in _iter_nodes(node)
        if _attr_contains(child, "data-e2e", ("comment-level", "comment-text"))
        or _node_has_class_fragment(child, COMMENT_TEXT_CLASS_HINTS)
    ]
    for candidate in preferred:
        text = _node_text(candidate)
        if _looks_like_rendered_comment_text(text, author_nickname):
            return text

    for paragraph in (child for child in _iter_nodes(node) if child.tag == "p"):
        text = _node_text(paragraph)
        if _looks_like_rendered_comment_text(text, author_nickname):
            return text

    return ""


def _looks_like_rendered_comment_text(text: str, author_nickname: str | None) -> bool:
    if not text:
        return False
    if author_nickname and text == author_nickname:
        return False
    lower_text = text.lower()
    if lower_text in {"reply", "balas", "like", "suka"}:
        return False
    if re.fullmatch(r"[\d\s.,]+[kmb]?", lower_text):
        return False
    if re.search(r"\b(reply|balas)\b", lower_text) and len(text.split()) <= 5:
        return False
    if re.fullmatch(r"(view|lihat|tampilkan)\s+\d[\d.,kmb\s]*(repl(?:y|ies)|balasan)", lower_text):
        return False
    return True


def _extract_html_like_count(node: _HtmlNode) -> int | None:
    count_nodes = [
        child
        for child in _iter_nodes(node)
        if _attr_contains(child, "data-e2e", ("comment-like-count",))
        or _node_has_class_fragment(child, LIKE_COUNT_CLASS_HINTS)
    ]
    for count_node in count_nodes:
        value = _parse_compact_count(_node_text(count_node))
        if value is not None:
            return value
    return None


def _extract_html_reply_count(node: _HtmlNode) -> int | None:
    text = _node_text(node)
    match = re.search(
        r"\b(?:view|lihat|tampilkan)\s+([\d.,]+\s*(?:k|m|b|rb|ribu|jt|juta)?)\s+(?:repl(?:y|ies)|balasan)\b",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return _parse_compact_count(match.group(1))


def _extract_html_create_time(node: _HtmlNode) -> str | None:
    time_node = _first_descendant_with_attr_fragment(node, "data-e2e", ("comment-time",))
    if time_node is not None:
        text = _node_text(time_node)
        return text or None

    for paragraph in (child for child in _iter_nodes(node) if child.tag == "p"):
        text = _node_text(paragraph)
        match = re.match(r"(.+?)\s+(?:reply|balas)\b", text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip() or None
    return None


def _extract_html_comment_id(node: _HtmlNode) -> str | None:
    for child in (node, *_iter_nodes(node)):
        for key in ("data-comment-id", "data-cid", "comment-id"):
            value = child.attrs.get(key)
            if value:
                return value
    return None


def _is_reply_comment_node(node: _HtmlNode) -> bool:
    current = node
    while current is not None:
        class_name = current.attrs.get("class", "").lower()
        data_e2e = current.attrs.get("data-e2e", "").lower()
        if "reply" in class_name or "reply" in data_e2e or "balasan" in data_e2e:
            return True
        current = current.parent
    return False


def _iter_nodes(node: _HtmlNode) -> Iterable[_HtmlNode]:
    for child in node.children:
        if isinstance(child, _HtmlNode):
            yield child
            yield from _iter_nodes(child)


def _first_descendant_with_class(node: _HtmlNode, hints: tuple[str, ...]) -> _HtmlNode | None:
    return next((child for child in _iter_nodes(node) if _node_has_class_fragment(child, hints)), None)


def _first_descendant_with_attr_fragment(
    node: _HtmlNode,
    attr_name: str,
    hints: tuple[str, ...],
) -> _HtmlNode | None:
    return next((child for child in _iter_nodes(node) if _attr_contains(child, attr_name, hints)), None)


def _node_has_class_fragment(node: _HtmlNode, hints: tuple[str, ...]) -> bool:
    return _attr_contains(node, "class", hints)


def _attr_contains(node: _HtmlNode, attr_name: str, hints: tuple[str, ...]) -> bool:
    value = node.attrs.get(attr_name, "").lower()
    return any(hint.lower() in value for hint in hints)


def _node_text(node: _HtmlNode | None) -> str:
    if node is None or node.tag in {"script", "style", "noscript"}:
        return ""
    parts: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif child.tag not in {"script", "style", "noscript"}:
            child_text = _node_text(child)
            if child_text:
                parts.append(child_text)
    return _clean_text(" ".join(parts))


def _node_outer_html(node: _HtmlNode | str) -> str:
    if isinstance(node, str):
        return escape(node)
    if node.tag == "document":
        return "".join(_node_outer_html(child) for child in node.children)
    attrs = "".join(
        f' {escape(key, quote=True)}="{escape(value, quote=True)}"' if value else f" {escape(key, quote=True)}"
        for key, value in node.attrs.items()
    )
    if node.tag in VOID_TAGS:
        return f"<{node.tag}{attrs}>"
    children = "".join(_node_outer_html(child) for child in node.children)
    return f"<{node.tag}{attrs}>{children}</{node.tag}>"


def _unique_id_from_href(href: str) -> str | None:
    if not href:
        return None
    path = urlparse(href).path
    for part in path.split("/"):
        if part.startswith("@") and len(part) > 1:
            return part[1:]
    return None


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _parse_compact_count(value: str) -> int | None:
    text = _clean_text(value).lower()
    if not text:
        return None
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*(k|m|b|rb|ribu|jt|juta)?", text)
    if not match:
        return None

    number_text = match.group(1)
    suffix = match.group(2)
    if suffix:
        number = float(number_text.replace(",", "."))
    elif re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", number_text):
        number = float(re.sub(r"[.,]", "", number_text))
    else:
        number = float(number_text.replace(",", "")) if "," in number_text and "." not in number_text else float(number_text)

    multiplier = {
        "k": 1_000,
        "rb": 1_000,
        "ribu": 1_000,
        "m": 1_000_000,
        "jt": 1_000_000,
        "juta": 1_000_000,
        "b": 1_000_000_000,
    }.get(suffix, 1)
    return int(number * multiplier)


def _safe_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
