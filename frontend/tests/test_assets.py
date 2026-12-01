"""Copying the theme's static files and the assets that belong to content."""

import re

import pytest

from build import asset_manifest, copy_assets, load_site, load_theme, render_site

HASHED_CSS = re.compile(r"^styles\.[0-9a-f]{8}\.css$")
HASHED_JS = re.compile(r"^(?:site|aoi-map)\.[0-9a-f]{8}\.js$")
HASHED_COVER = re.compile(r"^(?:cover|fig)\.[0-9a-f]{8}\.png$")


@pytest.fixture
def built(fixture_content, theme_dir, tmp_path):
    site = load_site(fixture_content)
    theme = load_theme(theme_dir, site.settings)
    out = tmp_path / "site"
    render_site(site, theme, out)
    copy_assets(site, theme, out)
    return out


def test_the_theme_static_files_land_at_the_root_with_fingerprints(built):
    css_files = [p.name for p in (built / "css").iterdir()]
    js_files = sorted(p.name for p in (built / "js").iterdir())
    assert len(css_files) == 1 and HASHED_CSS.match(css_files[0])
    assert len(js_files) == 2 and all(HASHED_JS.match(name) for name in js_files)

    html = (built / "index.html").read_text("utf-8")
    assert f'href="/css/{css_files[0]}"' in html


def test_an_items_assets_land_beside_its_page(built):
    post_covers = [p.name for p in (built / "posts" / "hello-world" / "assets").iterdir()]
    pub_covers = [p.name for p in (built / "publications" / "veredas" / "assets").iterdir()]
    assert len(post_covers) == 1 and HASHED_COVER.match(post_covers[0])
    assert len(pub_covers) == 1 and HASHED_COVER.match(pub_covers[0])


def test_the_bibliography_is_published_so_it_can_be_linked(built):
    assert (built / "publications" / "veredas" / "cite.bib").is_file()


def test_the_markdown_source_is_not_published(built):
    assert not (built / "posts" / "hello-world" / "content.en.md").exists()
    assert not (built / "posts" / "hello-world" / "content.pt.md").exists()


def test_global_assets_land_under_assets(make_content, theme_dir, tmp_path):
    """Builds its own tree: writing into the shared fixture needs a directory
    git cannot track, since it would be empty, and only one machine had it."""
    root = make_content({"assets/favicon.svg": "<svg/>"})
    site = load_site(root)
    theme = load_theme(theme_dir, site.settings)
    out = tmp_path / "out"
    copy_assets(site, theme, out)
    assert (out / "assets" / "favicon.svg").is_file()


def test_an_unchanged_file_is_not_copied_again(fixture_content, theme_dir, tmp_path):
    site = load_site(fixture_content)
    theme = load_theme(theme_dir, site.settings)
    out = tmp_path / "site"
    copy_assets(site, theme, out)
    target = out / asset_manifest(site, theme)["css/styles.css"]
    before = target.stat().st_mtime_ns

    copied = copy_assets(site, theme, out)
    assert target.stat().st_mtime_ns == before
    assert target not in copied


def test_a_changed_file_is_copied_again(fixture_content, theme_dir, tmp_path):
    site = load_site(fixture_content)
    theme = load_theme(theme_dir, site.settings)
    out = tmp_path / "site"
    copy_assets(site, theme, out)

    target = out / asset_manifest(site, theme)["css/styles.css"]
    target.write_text("stale", encoding="utf-8")
    import os

    os.utime(target, (0, 0))

    assert target in copy_assets(site, theme, out)
    assert target.read_text(encoding="utf-8") != "stale"


def test_changing_a_cover_prunes_the_old_fingerprinted_copy(make_content, theme_dir, tmp_path):
    root = make_content(
        {
            "posts/posts.toml": '[section]\nkind = "post"\n',
            "posts/p/content.en.md": (
                "---\ntitle: P\ndate: 2026-01-01\nlanguage: en\ncover: assets/cover.png\n---\n\nHi.\n"
            ),
            "posts/p/assets/cover.png": "v1",
        }
    )
    out = tmp_path / "site"
    site = load_site(root)
    theme = load_theme(theme_dir, site.settings)
    copy_assets(site, theme, out)
    first = list((out / "posts" / "p" / "assets").iterdir())
    assert len(first) == 1

    (root / "posts" / "p" / "assets" / "cover.png").write_text("v2", encoding="utf-8")
    copy_assets(site, theme, out)
    second = list((out / "posts" / "p" / "assets").iterdir())
    assert len(second) == 1
    assert second[0].name != first[0].name
