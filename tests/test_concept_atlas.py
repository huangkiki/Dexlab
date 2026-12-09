"""Concept atlas source and generated-page regression tests."""

import html
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scripts.concept_atlas import (
    DISTILLATION_DECISIONS,
    _normalize_relations,
    chinese_search_terms,
    distillation_groups,
    distillation_markdown,
    load_atlas,
    prepare_concept_pages,
    render_dialog,
    render_field,
    render_homepage_distillations,
    synthesis_updated_map,
)


class ConceptAtlasTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[1]

    @classmethod
    def setUpClass(cls):
        cls.atlas = load_atlas()

    def test_solver_tokens_are_canonical_concepts_with_separate_registrations(self):
        solver_entries = [item for item in self.atlas["concepts"] if item["group"] == "solver"]
        self.assertEqual(len(solver_entries), 54)
        self.assertEqual(self.atlas["solver_concepts"], 54)
        self.assertEqual(self.atlas["solver_registrations"], 63)
        self.assertEqual(len({item["id"] for item in solver_entries}), 54)

    def test_cross_engine_tokens_are_merged_without_losing_context(self):
        by_id = {item["id"]: item for item in self.atlas["concepts"]}
        newton = by_id["solver-newton"]
        self.assertEqual(
            {context["engine"] for context in newton["contexts"]},
            {"Genesis", "MuJoCo", "SuperDex"},
        )
        self.assertEqual(newton["name"]["zh"], "Newton")

        cg = by_id["solver-cg"]
        self.assertEqual(
            {context["role"] for context in cg["contexts"]},
            {"constraint", "linear"},
        )
        self.assertEqual(cg["name"]["zh"], "CG")

        semi = by_id["solver-semiimplicit"]
        self.assertEqual(len(semi["contexts"]), 1)
        self.assertEqual(semi["name"]["zh"], "SemiImplicit")

        fp64 = by_id["solver-fp64"]
        self.assertEqual(fp64["name"]["zh"], "FP64")
        self.assertEqual([context["engine"] for context in fp64["contexts"]], ["SuperDex"])
        self.assertNotIn("SuperDex", fp64["name"]["zh"])

    def test_all_entries_are_bilingual_and_related_targets_exist(self):
        ids = {item["id"] for item in self.atlas["concepts"]}
        topic_ids = {topic["id"] for topic in self.atlas["topics"]}
        for item in self.atlas["concepts"]:
            fields = (
                ("name", "summary")
                if item["kind"] == "synthesis"
                else ("name", "summary", "body", "example", "confusions")
            )
            for field in fields:
                self.assertTrue(item[field]["zh"], (item["id"], field, "zh"))
                self.assertTrue(item[field]["en"], (item["id"], field, "en"))
            for relation in item["relations"]:
                self.assertIn(relation["target"], ids)
            if item["kind"] == "synthesis":
                date.fromisoformat(item["updated"])
                self.assertIn(item["topic"], topic_ids)
                self.assertTrue(item["tags"]["zh"], (item["id"], "tags", "zh"))
                self.assertTrue(item["tags"]["en"], (item["id"], "tags", "en"))
                if item.get("distillation"):
                    self.assertIn(item.get("decision"), DISTILLATION_DECISIONS)

    def test_synthesis_titles_match_full_article_headings(self):
        for item in self.atlas["concepts"]:
            if item["kind"] != "synthesis":
                continue
            for language in ("zh", "en"):
                if item["href"].startswith("_static/") and language == "en":
                    continue
                if item["href"].startswith("_static/"):
                    path = self.root / "docs/site" / item["href"]
                    heading = re.search(
                        r"<h1[^>]*>(.*?)</h1>",
                        path.read_text(errors="ignore"),
                        re.S,
                    )
                    title = re.sub(r"<[^>]+>", " ", heading.group(1))
                else:
                    path = (
                        self.root
                        / "docs/site"
                        / language
                        / item["href"].replace(".html", ".md")
                    )
                    heading = re.search(r"^# (.+)$", path.read_text(), re.M)
                    title = heading.group(1)
                self.assertEqual(
                    re.sub(r"\s+", "", item["name"][language]),
                    re.sub(r"\s+", "", title),
                    (item["id"], language),
                )

    def test_dangling_or_self_relations_are_rejected(self):
        concepts = [
            {
                "id": "one",
                "relations": [{"type": "related", "target": "missing"}],
            }
        ]
        with self.assertRaisesRegex(ValueError, "missing concept"):
            _normalize_relations(concepts)
        concepts = [{"id": "one", "relations": [{"type": "related", "target": "one"}]}]
        with self.assertRaisesRegex(ValueError, "itself"):
            _normalize_relations(concepts)

    def test_dialog_reuses_the_full_source_and_exposes_relation_data(self):
        rendered = render_dialog(self.atlas, "zh")
        self.assertEqual(rendered.count('class="concept-term '), len(self.atlas["concepts"]))
        self.assertIn('data-concept="penetration"', rendered)
        self.assertIn('data-kind="synthesis"', rendered)
        self.assertIn('href="failure-root-cause-atlas.html"', rendered)
        self.assertIn('data-concept="solver-fp64"', rendered)
        self.assertIn('data-name="FP64"', rendered)
        self.assertNotIn("<small>SuperDex</small>", rendered)
        self.assertIn("data-relations=", rendered)
        syntheses = sum(item["kind"] == "synthesis" for item in self.atlas["concepts"])
        self.assertIn(
            f"{len(self.atlas['concepts']) - syntheses} 个概念 · {syntheses} 篇研究总论",
            rendered,
        )

    def test_concept_field_keeps_topics_in_separate_article_band(self):
        rendered = render_field(self.atlas, "zh")
        syntheses = sum(item["kind"] == "synthesis" for item in self.atlas["concepts"])
        self.assertEqual(
            rendered.count("data-concept-wall-item"),
            len(self.atlas["concepts"]) - syntheses,
        )
        self.assertNotIn('class="concept-field-synthesis"', rendered)
        self.assertEqual(
            re.findall(r'class="concept-topic-link" href="([^"]+)"', rendered),
            [
                "complementarity-contact-models.html",
                "failure-root-cause-atlas.html",
                "cut-push.html",
                "cloth-comparison.html",
                "libero-workflow.html",
                "pd-soft-materials.html",
            ],
        )
        self.assertEqual(rendered.count('href="distillation.html"'), 1)
        self.assertEqual(rendered.count("<h2"), 1)
        self.assertIn('href="concepts/index.html" data-concept-open', rendered)
        self.assertIn('class="concept-topic-tag is-topic"', rendered)
        self.assertLess(
            rendered.index('class="concept-field"'),
            rendered.index('class="concept-topics"'),
        )
        # Homepage keeps watch-only / early-pilot distillation lists off the landing band.
        self.assertNotIn('class="concept-distillations"', rendered)
        self.assertIn('data-concept-target="solver-fp64">FP64</span>', rendered)

    def test_distillation_groups_share_bilingual_anchors_and_exclude_other_articles(self):
        article_ids = {
            "physicsnemo-contact-surrogates",
            "donic-bimanual-tracking",
            "neural-actuator-topic",
            "cloth-topic",
        }
        catalog = {
            "topics": self.atlas["topics"],
            "concepts": [
                item for item in self.atlas["concepts"] if item["id"] in article_ids
            ],
        }
        expected = [
            ("distill-physics-contact", "physicsnemo-contact-surrogates"),
            ("distill-skills-evaluation", "donic-bimanual-tracking"),
            ("distill-sim2real", "neural-actuator-topic"),
        ]
        for language in ("zh", "en"):
            groups = distillation_groups(catalog, language)
            membership = [
                (anchor, article["id"])
                for anchor, _, articles in groups
                for article in articles
            ]
            self.assertEqual(membership, expected)
            document = distillation_markdown(groups, language)
            self.assertIn('class="decision-legend"', document)
            for decision in DISTILLATION_DECISIONS:
                self.assertIn(f'data-decision="{decision}"', document)
            for anchor, title, items in groups:
                self.assertIn(f"({anchor})=\n## {title}", document)
                article = items[0]
                target = article["href"].removesuffix(".html") + ".md"
                self.assertIn(f"[{article['name'][language]}]({target})", document)
                self.assertIn(f'data-decision="{article["decision"]}"', document)
                self.assertIn(article["updated"], document)
            self.assertNotIn("cloth-comparison.md", document)

    def test_homepage_distillation_index_groups_every_article_by_taxonomy(self):
        for language in ("zh", "en"):
            groups = distillation_groups(self.atlas, language)
            rendered = render_homepage_distillations(groups, language)
            self.assertEqual(
                rendered.count('class="concept-distillation-topic"'),
                len(groups),
            )
            self.assertEqual(
                rendered.count('class="concept-distillation-link"'),
                sum(len(articles) for _, _, articles in groups),
            )
            self.assertEqual(
                rendered.count('class="decision-badge '),
                sum(len(articles) for _, _, articles in groups),
            )
            for anchor, title, articles in groups:
                self.assertIn(
                    f'href="distillation.html#{anchor}"',
                    rendered,
                )
                self.assertIn(html.escape(title), rendered)
                for article in articles:
                    self.assertIn(html.escape(article["name"][language]), rendered)
                    self.assertIn(f'href="{article["href"]}"', rendered)
                    self.assertIn(f'data-decision="{article["decision"]}"', rendered)
            self.assertNotIn("<h2", rendered)
            self.assertNotIn('href="distillation.html"', rendered)

    def test_blog_and_synthesis_pages_expose_latest_update_date(self):
        updated_map = synthesis_updated_map(self.atlas)
        distillation_dates = [
            item["updated"]
            for item in self.atlas["concepts"]
            if item.get("distillation") and item.get("updated")
        ]
        latest = max(distillation_dates)
        self.assertEqual(updated_map["distillation"], latest)
        self.assertEqual(updated_map["pd-soft-materials"], "2026-12-04")
        self.assertIn(latest, render_field(self.atlas, "zh"))
        self.assertIn(latest, render_field(self.atlas, "en"))

    def test_generated_pages_keep_the_source_of_truth_and_fix_local_links(self):
        with tempfile.TemporaryDirectory() as directory:
            language_dir = Path(directory) / "zh"
            language_dir.mkdir()
            prepare_concept_pages(language_dir)
            page = (language_dir / "concepts/penetration.md").read_text()
            self.assertIn("# 穿模", page)
            self.assertIn("../failure-root-cause-atlas.md", page)
            self.assertNotIn("](failure-root-cause-atlas.html)", page)
            evidence = (language_dir / "concepts/evidence-boundary.md").read_text()
            self.assertIn("../failure-root-cause-atlas.md", evidence)
            self.assertNotIn("](sim-to-real-gap.md)", evidence)
            fp64 = (language_dir / "concepts/solver-fp64.md").read_text()
            self.assertIn("# FP64", fp64)
            self.assertIn("## 登记上下文", fp64)
            self.assertIn("**SuperDex**", fp64)
            self.assertNotIn("SuperDex · 进阶", fp64)
            self.assertTrue((language_dir / "concepts/index.md").exists())
            index = (language_dir / "concepts/index.md").read_text()
            self.assertIn("](../solver-taxonomy.md)", index)
            self.assertIn("](../engines.md)", index)
            self.assertIn("../failure-root-cause-atlas.md", index)
            self.assertNotIn("](failure-root-cause-atlas.html)", index)
            static_link = '<a href="../_static/research/dexterous-simulation.html">'
            self.assertIn(static_link, index)
            self.assertNotIn("dexterous-simulation.md", index)
            self.assertIn("FP64 <solver-fp64>", index)
            contact = (language_dir / "concepts/contact.md").read_text()
            self.assertIn(static_link, contact)
            self.assertNotIn("dexterous-simulation.md", contact)
            for item in self.atlas["concepts"]:
                if item["kind"] in {"concept", "solver"}:
                    self.assertIn(f"<{item['id']}>", index)
            self.assertEqual(
                len(list((language_dir / "concepts").glob("*.md"))),
                sum(
                    item["kind"] in {"concept", "solver"}
                    for item in self.atlas["concepts"]
                ) + 1,
            )
            self.assertFalse(
                (language_dir / "concepts/sim-to-real-gap.md").exists()
            )

    def test_user_vocabulary_and_energy_aliases_route_to_canonical_terms(self):
        data = self.atlas
        self.assertIn("energy-exchange", {item["id"] for item in data["concepts"]})
        energy = next(item for item in data["concepts"] if item["id"] == "energy-exchange")
        self.assertIn("能量传递", energy["aliases"]["zh"])
        self.assertIn("能力交换", energy["aliases"]["zh"])
        inertia = next(item for item in data["concepts"] if item["id"] == "inertia")
        self.assertNotIn("质量矩阵", inertia["aliases"]["zh"])

    def test_soft_material_concepts_are_on_the_wall_and_in_the_search_dictionary(self):
        by_id = {item["id"]: item for item in self.atlas["concepts"]}
        expected = {
            "projective-dynamics": ("投影动力学", "Projective Dynamics"),
            "hyperelasticity": ("超弹性", "Hyperelasticity"),
            "near-incompressibility": ("近不可压缩性", "Near-incompressibility"),
            "differentiable-simulation": ("可微仿真", "Differentiable simulation"),
        }
        for concept_id, (zh, en) in expected.items():
            item = by_id[concept_id]
            self.assertEqual(item["name"], {"zh": zh, "en": en})
            self.assertNotEqual(item["kind"], "synthesis")
            self.assertIn("pd-soft-materials", {r["target"] for r in item["relations"]})
        rendered = render_field(self.atlas, "zh")
        self.assertIn('data-concept-target="projective-dynamics"', rendered)
        terms = chinese_search_terms(self.atlas)
        for phrase in ("投影动力学", "超弹性", "近不可压缩性", "可微仿真", "世界模型"):
            self.assertIn(phrase, terms)
        self.assertTrue(all(2 <= len(term) <= 8 for term in terms))


if __name__ == "__main__":
    unittest.main()
