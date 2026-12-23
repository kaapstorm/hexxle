from testsweet import test

from hexxle.site import site_server
from tests.browser.support import open_page
from tests.fixture_paths import PUZZLES

# Where the page's icon and its home-screen icon are linked to.
LINKS = """
() => ['icon', 'apple-touch-icon'].map((rel) => {
  const link = document.querySelector('link[rel="' + rel + '"]');
  return link ? link.href : null;
})
"""


@test
def the_page_links_icons_that_the_site_serves():
    with site_server(puzzles_dir=PUZZLES) as base, open_page(base) as page:
        icon, touch_icon = page.evaluate(LINKS)
        assert icon and touch_icon
        types = []
        for href in (icon, touch_icon):
            response = page.request.get(href)
            assert response.ok, href
            types.append(response.headers['content-type'])
    assert types == ['image/svg+xml', 'image/png']
