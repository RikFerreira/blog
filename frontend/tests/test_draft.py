"""The `draft` flag: written, kept on disk, but not published."""

import pytest

from build import ContentError, copy_assets, load_site, load_theme, render_site

SECTION = '[section]\nkind = "post"\nfilter = "tags"\n'


def _post(title, date, *, extra=""):
    return f"---\ntitle: {title}\ndate: {date}\nlanguage: en\n{extra}---\n\nBody.\n"


@pytest.fixture
def tree(make_content):
    """One published post and one draft, side by side."""
    return make_content(
        {
            "posts/posts.toml": SECTION,
            "posts/live/content.en.md": _post("Live", "2026-02-01", extra="tags: [GIS]\n"),
            "posts/hidden/content.en.md": _post(
                "Hidden", "2026-03-01", extra="draft: true\ntags: [Secret]\n"
            ),
        }
    )


@pytest.fixture
def build(theme_dir, tmp_path):
    def _build(root, **kwargs):
        site = load_site(root, **kwargs)
        theme = load_theme(theme_dir, site.settings)
        out = tmp_path / "out"
        render_site(site, theme, out)
        copy_assets(site, theme, out)
        return site, out

    return _build


# --------------------------------------------------------------------------
# the flag
# --------------------------------------------------------------------------

def test_a_draft_is_left_out_of_its_section(tree):
    slugs = [item.slug for item in load_site(tree).sections["posts"].items]
    assert slugs == ["live"]


def test_an_item_without_the_key_is_published(tree):
    item = load_site(tree).sections["posts"].items[0]
    assert item.draft is False


def test_draft_false_is_published(make_content):
    root = make_content(
        {
            "posts/posts.toml": SECTION,
            "posts/x/content.en.md": _post("X", "2026-01-01", extra="draft: false\n"),
        }
    )
    assert [i.slug for i in load_site(root).sections["posts"].items] == ["x"]


def test_draft_must_be_a_boolean(make_content):
    root = make_content(
        {
            "posts/posts.toml": SECTION,
            "posts/x/content.en.md": _post("X", "2026-01-01", extra="draft: soon\n"),
        }
    )
    with pytest.raises(ContentError, match="draft"):
        load_site(root)


def test_the_draft_file_is_still_there(tree):
    """Not published is not deleted: the point is to finish it later."""
    load_site(tree)
    assert (tree / "posts" / "hidden" / "content.en.md").is_file()


# --------------------------------------------------------------------------
# what the build leaves out
# --------------------------------------------------------------------------

def test_no_page_is_written_for_a_draft(tree, build):
    _, out = build(tree)
    assert (out / "posts" / "live" / "index.html").is_file()
    assert not (out / "posts" / "hidden").exists()


def test_a_draft_is_absent_from_the_section_index(tree, build):
    _, out = build(tree)
    html = (out / "posts" / "index.html").read_text("utf-8")
    assert "Live" in html
    assert "Hidden" not in html


def test_a_draft_contributes_no_tags_to_the_filter_bar(tree, build):
    _, out = build(tree)
    html = (out / "posts" / "index.html").read_text("utf-8")
    assert "Secret" not in html


def test_a_draft_stays_off_the_homepage(tree, build):
    _, out = build(tree)
    assert "Hidden" not in (out / "index.html").read_text("utf-8")


def test_a_draft_publishes_none_of_its_assets(make_content, build):
    root = make_content(
        {
            "posts/posts.toml": SECTION,
            "posts/hidden/content.en.md": _post("Hidden", "2026-01-01", extra="draft: true\n"),
            "posts/hidden/assets/secret.png": "",
        }
    )
    _, out = build(root)
    assert not (out / "posts" / "hidden").exists()


def test_a_draft_geometry_is_not_drawn_on_the_map(make_content, build):
    root = make_content(
        {
            "publications/publications.toml": '[section]\nkind = "publication"\nmap = true\n',
            "publications/shown/content.en.md": _post(
                "Shown", "2026-01-01", extra="aoi_wkt: POLYGON ((0 0, 1 0, 1 1, 0 0))\n"
            ),
            "publications/hidden/content.en.md": _post(
                "Hidden",
                "2026-02-01",
                extra="draft: true\naoi_wkt: POLYGON ((9 9, 8 9, 8 8, 9 9))\n",
            ),
        }
    )
    _, out = build(root)
    import json

    collection = json.loads((out / "publications" / "aois.geojson").read_text("utf-8"))
    assert [f["id"] for f in collection["features"]] == ["shown"]


# --------------------------------------------------------------------------
# previewing one
# --------------------------------------------------------------------------

def test_drafts_can_be_included_on_purpose(tree, build):
    """Otherwise the only way to see a draft is to publish it."""
    site, out = build(tree, include_drafts=True)
    assert [item.slug for item in site.sections["posts"].items] == ["hidden", "live"]
    assert (out / "posts" / "hidden" / "index.html").is_file()


def test_an_included_draft_is_marked_as_one(tree, build):
    _, out = build(tree, include_drafts=True)
    html = (out / "posts" / "hidden" / "index.html").read_text("utf-8")
    assert "draft" in html.lower()
