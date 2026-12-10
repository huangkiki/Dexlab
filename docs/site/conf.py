"""Bilingual documentation; building it never imports a physics runtime."""
import os
from pathlib import Path
import sys
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from concept_atlas import (
    ATLAS_PATH,
    TOPIC_TAXONOMY_PATH,
    chinese_search_terms,
    distillation_groups,
    distillation_markdown,
    home_context,
    load_atlas,
    synthesis_updated_map,
)

project = 'DexLab'
author = 'Kiki Huang'
copyright = '2026, DexLab contributors'
release = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
language = os.environ.get('DEXLAB_DOCS_LANGUAGE', 'zh_CN')
assert language in ('zh_CN', 'en')
content_language = 'zh' if language == 'zh_CN' else 'en'
atlas = load_atlas()
distillations = distillation_groups(atlas, content_language)
page_updated_by_route = synthesis_updated_map(atlas)
extensions = ['myst_parser', 'sphinx_design', 'sphinx.ext.mathjax']
source_suffix = {'.md': 'markdown'}
root_doc = 'index'
myst_enable_extensions = ['colon_fence', 'deflist', 'dollarmath', 'amsmath']
myst_heading_anchors = 6
html_theme = 'pydata_sphinx_theme'
html_title = 'DexLab · ' + ('仿真器与模型共同进化' if language == 'zh_CN' else 'Simulator and model co-evolution')
html_static_path = [str(HERE / '_static'), str(ROOT / 'docs/evidence')]
html_css_files = [
    'dexlab.css',
    'simulation-learning.css',
    'reader-page.css',
    'concept-atlas.css',
    'site-chrome.css',
]
html_js_files = [
    ('cutting.js', {'defer': 'defer'}),
    ('live-lab.js', {'defer': 'defer'}),
    ('learning-diagrams.js', {'type': 'module'}),
    ('reader-page.js', {'defer': 'defer'}),
]
templates_path = [str(HERE / '_templates')]
html_additional_pages = {'blog': 'legacy-blog.html'}
html_show_sourcelink = False
html_theme_options = {
    'logo': {'text': 'DexLab'},
    'github_url': 'https://github.com/huangkiki/Dexlab',
    'navigation_depth': 2,
    'show_nav_level': 1,
    'header_links_before_dropdown': 6,
    'navbar_end': ['theme-switcher', 'languages', 'navbar-icon-links'],
    'footer_start': ['copyright'],
    'footer_end': ['sphinx-version', 'theme-version'],
}
html_context = {
    'default_mode': 'light',
    'site_is_chinese': language == 'zh_CN',
    'other_language': 'English' if language == 'zh_CN' else '简体中文',
    'other_language_root': '../../en/latest/' if language == 'zh_CN' else '../../zh-cn/latest/',
    'distillation_topics': [(anchor, title) for anchor, title, _ in distillations],
}


def setup(app):
    lessons = [
        ('learning', '从一个问题开始', 'Start with a question'),
        ('mujoco-learning/step', '一步仿真，几种时间', 'One step, several clocks'),
        ('mujoco-learning/contact', '接触、摩擦与求解', 'Contact, friction and solving'),
        ('mujoco-learning/mujoco4', '读懂 MuJoCo 4', 'Understand MuJoCo 4'),
        ('mujoco-learning/sleeping', '原生岛屿休眠（中英对照）', 'Native island sleeping (bilingual)'),
        ('mujoco-learning/performance', '性能与运行路径', 'Performance and execution'),
        ('mujoco-learning/diagnosis', '从失败到下一次改进', 'From failure to improvement'),
    ]

    def select_home_template(app, pagename, templatename, context, doctree):
        if templatename == 'legacy-blog.html':
            return templatename
        # Nested course pages need a language switch relative to their own route.
        context['other_language_root'] = '../' * (len(pagename.split('/')) + 1) + (
            'en/latest/' if app.config.language == 'zh_CN' else 'zh-cn/latest/')
        if pagename == 'index':
            context['homepage_is_chinese'] = app.config.language in ('zh_CN', 'zh')
            homepage = home_context('zh' if app.config.language == 'zh_CN' else 'en')
            context.update(homepage)
            marker = '<div id="concept-field-slot"></div>'
            if marker not in context['body']:
                raise RuntimeError('Homepage concept-field slot is missing')
            context['body'] = context['body'].replace(
                marker,
                f'<div id="concept-field-slot">{homepage["concept_field_html"]}</div>',
                1,
            )
            return 'research-home.html'
        for index, (route, _, _) in enumerate(lessons):
            if pagename == route:
                context.update(
                    learning_is_chinese=app.config.language == 'zh_CN',
                    learning_lessons=lessons,
                    learning_index=index,
                )
                return 'simulation-learning.html'
        context['reader_is_chinese'] = app.config.language == 'zh_CN'
        context['page_updated'] = page_updated_by_route.get(pagename)
        return 'reader-page.html'

    def read_distillation_index(app, docname, source):
        if docname == 'distillation':
            app.env.note_dependency(ATLAS_PATH)
            app.env.note_dependency(TOPIC_TAXONOMY_PATH)
            source[0] += '\n\n' + distillation_markdown(distillations, content_language)

    app.connect('html-page-context', select_home_template)
    app.connect('source-read', read_distillation_index)

    # Sphinx 9.1 selects the JS constructor from language_name, but Chinese
    # indexing deliberately uses english-stemmer.js. Retain Chinese tokenization
    # and register multi-character domain terms from the concept atlas.
    from sphinx.search.zh import SearchChinese

    class ChineseSearch(SearchChinese):
        language_name = 'English'

        def __init__(self, options):
            super().__init__(options)
            try:
                import jieba
            except ImportError:
                return
            # jieba.cut_for_search reads the default tokenizer, so registering
            # atlas phrases here also affects the index built by this process.
            for term in chinese_search_terms(atlas):
                jieba.add_word(term)

    app.add_search_language(ChineseSearch)
