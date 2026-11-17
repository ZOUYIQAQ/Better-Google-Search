import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


# 用实页的容器层级和原生列位复现知识面板移入结果区后的宽度。
def check_result_width():
    cards = ''.join(
        f'<div class="MjjYud"><a href="https://example.com/{i}"><h3>网页结果 {i}</h3></a>'
        '<cite>example.com</cite><p>搜索结果摘要</p></div>'
        for i in range(4)
    )
    html = f'''<!doctype html><html><head><style>
    body {{margin:0}}
    #center_col.ufC5Cb {{grid-column:2 / span 12}}
    </style></head><body>
    <main id="rcnt"><div style="display:contents">
      <div id="center_col" class="ufC5Cb"><div id="gevUs"><div id="search">
        <div><div id="rso" class="dURPMd">{cards}</div></div>
      </div></div></div>
      <div id="rhs"><div>小红书知识面板和相关信息</div></div>
    </div></main></body></html>'''
    source = (ROOT / 'search-quiet-cards.user.js').read_text()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(
            headless=True, executable_path=os.environ.get('CHROMIUM_EXECUTABLE')
        )
        try:
            for columns, width in [(2, 1909), (1, 1909), (2, 390)]:
                page = browser.new_page(viewport={'width': width, 'height': 900})
                page.add_init_script(f'''
                    window.GM_getValue = (key, fallback) => key.endsWith('.columns') ? {columns}
                      : key.endsWith('.autoLoad') || key.endsWith('.motion') ? false : fallback;
                    window.GM_setValue = () => {{}};
                    window.GM_registerMenuCommand = () => 1;
                    window.GM_unregisterMenuCommand = () => {{}};
                    window.GM_addValueChangeListener = () => 1;
                ''' + source)
                page.route('**/*', lambda route: route.fulfill(content_type='text/html', body=html)
                           if route.request.is_navigation_request() else route.abort())
                page.goto('https://www.google.com/search?q=小红书', timeout=10000)
                page.wait_for_selector('#rso > #rhs', timeout=5000)
                page.wait_for_function(f'document.documentElement.dataset.gqcColumns === "{columns}"')
                page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
                layout = page.locator('#rcnt').bounding_box()
                results = page.locator('#rso').bounding_box()
                left = page.locator('.gqc-card').nth(0).bounding_box()
                right = page.locator('.gqc-card').nth(1).bounding_box()
                assert abs(results['x'] - layout['x']) < 1, (columns, width, layout, results)
                assert abs(results['width'] - layout['width']) < 1, (columns, width, layout, results)
                if columns == 2 and width >= 1100:
                    assert abs(left['width'] - (layout['width'] - 20) / 2) < 1, left
                    assert abs(right['x'] - left['x'] - left['width'] - 20) < 1, (left, right)
                else:
                    assert abs(left['width'] - layout['width']) < 1, left
                    assert abs(right['x'] - left['x']) < 1, (left, right)
                print(f'{width} 像素、设置 {columns} 列：结果宽 {results["width"]}，首卡宽 {left["width"]}')
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    check_result_width()
