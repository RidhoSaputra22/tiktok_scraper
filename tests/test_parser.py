from tiktok_comment_scraper.parser import (
    extract_comments,
    extract_comments_from_rendered_html,
    is_comment_response_url,
)


def test_is_comment_response_url():
    assert is_comment_response_url("https://www.tiktok.com/api/comment/list/?aweme_id=1")
    assert is_comment_response_url("https://www.tiktok.com/api/comment/list/reply/?comment_id=1")
    assert not is_comment_response_url("https://www.tiktok.com/api/user/detail/")


def test_extract_comments_from_nested_payload():
    payload = {
        "comments": [
            {
                "cid": "c1",
                "aweme_id": "v1",
                "text": "Halo dunia",
                "digg_count": 12,
                "reply_comment_total": 2,
                "create_time": 1700000000,
                "user": {"unique_id": "user_a", "nickname": "User A", "uid": "u1"},
            }
        ]
    }
    comments = extract_comments(payload, video_url="https://www.tiktok.com/@x/video/v1")
    assert len(comments) == 1
    assert comments[0].comment_id == "c1"
    assert comments[0].text == "Halo dunia"
    assert comments[0].author_unique_id == "user_a"
    assert comments[0].like_count == 12
    assert comments[0].reply_count == 2
    assert comments[0].create_time == "2023-11-14T22:13:20+00:00"


def test_extract_comments_deduplicates():
    comment = {
        "cid": "c1",
        "text": "duplicate",
        "user": {"unique_id": "u"},
    }
    payload = {"a": [comment], "b": {"nested": comment}}
    comments = extract_comments(payload, video_url="url", fallback_video_id="v1")
    assert len(comments) == 1
    assert comments[0].video_id == "v1"


def test_extract_comments_from_rendered_html():
    html = """
    <html>
      <body>
        <div class="css-1mzopna-7937d88b--DivCommentObjectWrapper eppvrxn10">
          <div class="css-116ki31-7937d88b--DivCommentItemWrapper eppvrxn0">
            <a href="/@kanrrebus33"><img src="avatar.jpg"></a>
            <div class="css-3qifq2-7937d88b--DivCommentContentContainer">
              <a href="https://www.tiktok.com/@kanrrebus33">
                <span data-e2e="comment-username-1">Smile bro:)</span>
              </a>
              <p data-e2e="comment-level-1">
                <span>[Sticker] Alasan gw mau jadi orang kaya</span>
              </p>
              <p><span>4-5</span><span>Reply</span></p>
            </div>
            <span data-e2e="comment-like-count">74.6K</span>
            <button>View 94 replies</button>
          </div>
          <div class="css-reply--DivReplyContainer">
            <div class="css-116ki31-7937d88b--DivCommentItemWrapper eppvrxn0">
              <div class="css-3qifq2-7937d88b--DivCommentContentContainer">
                <a href="/@xyikyy"><span data-e2e="comment-username-1">Xyikyy</span></a>
                <p data-e2e="comment-level-1"><span>"sehidup semati"🥺</span></p>
                <p><span>4-3</span><span>Reply</span></p>
              </div>
              <span data-e2e="comment-like-count">12</span>
            </div>
          </div>
        </div>
      </body>
    </html>
    """
    comments = extract_comments_from_rendered_html(
        html,
        video_url="https://www.tiktok.com/@aldo_wijaya/video/7624446872282860822",
        fallback_video_id="7624446872282860822",
    )

    assert len(comments) == 2
    assert comments[0].author_unique_id == "kanrrebus33"
    assert comments[0].author_nickname == "Smile bro:)"
    assert comments[0].text == "[Sticker] Alasan gw mau jadi orang kaya"
    assert comments[0].like_count == 74600
    assert comments[0].reply_count == 94
    assert comments[0].create_time == "4-5"
    assert not comments[0].is_reply
    assert comments[1].author_unique_id == "xyikyy"
    assert comments[1].text == '"sehidup semati"🥺'
    assert comments[1].is_reply
