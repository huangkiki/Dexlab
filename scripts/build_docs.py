"""Build both public documentation languages without installing DexLab."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from build_visual_research import update as check_visual_research
from concept_atlas import prepare_concept_pages
from learning_docs import copy_course_assets, prepare_courses
from paper_sharing import prepare_paper_readers
from performance_board import prepare_performance_board
from render_garment_fold_evidence import _expected_outputs as garment_fold_outputs
from research_experience import update as check_research_experience
from task_coverage import update as check_task_coverage

ROOT = Path(__file__).resolve().parents[1]


def _check_garment_fold():
    stale = [
        str(path.relative_to(ROOT))
        for path, content in garment_fold_outputs().items()
        if not path.exists() or path.read_text(encoding='utf-8') != content
    ]
    if stale:
        raise SystemExit('Garment-fold comparison is stale: ' + ', '.join(stale))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/_build/html')
    parser.add_argument('--jobs', default='auto', help='Sphinx parallel worker count (default: auto)')
    args = parser.parse_args()

    # Run all four ledger checks in-process (avoids 4 cold Python startups).
    check_task_coverage(ROOT, check=True)
    check_research_experience(ROOT, check=True)
    check_visual_research(ROOT, check_only=True)
    _check_garment_fold()

    output = args.output.resolve()
    doctree_root = output.parent / 'doctrees'
    source = ROOT / 'docs/site'
    papers = prepare_paper_readers(source)
    targets = [('zh', 'zh_CN', 'zh-cn'), ('en', 'en', 'en')]

    prepared = {}
    for directory, language, route in targets:
        prepare_concept_pages(source / directory)
        prepared[route] = prepare_courses(source / directory)

    def build_lang(target):
        directory, language, route = target
        destination = output / route / 'latest'
        doctrees = doctree_root / route
        subprocess.run([
            sys.executable, '-m', 'sphinx', '-W', '--keep-going', '-n',
            '-j', str(args.jobs), '-d', str(doctrees), '-b', 'html',
            '-c', str(source), str(source / directory), str(destination),
        ], env={**os.environ, 'DEXLAB_DOCS_LANGUAGE': language}, check=True)
        copy_course_assets(destination, prepared[route])
        for path, html in papers.items():
            (destination / path).write_text(html, encoding='utf-8')

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(build_lang, targets))

    prepare_performance_board(output, require_reviewed=os.environ.get('GITHUB_REF') == 'refs/heads/main')
    (output / 'index.html').write_text(
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0;url=zh-cn/latest/index.html">'
        '<title>DexLab 文档</title></head><body>'
        '<a href="zh-cn/latest/index.html">中文文档</a> · '
        '<a href="en/latest/index.html">English documentation</a></body></html>\n'
    )
    (output / '.nojekyll').touch()
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    (output / 'build-info.json').write_text(json.dumps({'source_revision': revision}) + '\n')


if __name__ == '__main__':
    main()
