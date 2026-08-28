import base64
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
NODE_SCRIPTS = ROOT / "nodes" / "character-design-director" / "scripts"
if str(NODE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(NODE_SCRIPTS))

from scripts.init_character_package import create_package
from scripts.validate_character_package import (
    validate_package,
    validate_person_form_library,
    validate_preview_libraries,
    validate_style_library,
)
from scripts.build_library_preview_prompts import validate_catalog
from character_director import (
    apply_person_form,
    build_character_context_request,
    build_director_candidate_prompt,
    build_gallery_selection_message,
    build_holistic_revision_prompt,
    build_post_delivery_message,
    load_person_form_library,
    parse_design_overrides,
    plan_intake,
    prepare_director_plan,
    resolve_gallery_path,
    resolve_locks,
    score_direction,
    selected_person_form,
)

STYLE_LIBRARY = ROOT / "references" / "style-library.yaml"
PERSON_FORM_LIBRARY = (
    ROOT / "nodes" / "character-design-director" / "references" / "person-form-library.yaml"
)

ONE_BY_ONE_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class TestCharacterPackage(unittest.TestCase):
    def test_dual_input_intake(self):
        # Empty sources
        res = plan_intake([])
        self.assertEqual(res["status"], "needs_character_context")
        self.assertEqual(res["input_mode"], "unknown")

        # Image input
        res_img = plan_intake([{"type": "local_image", "value": "C:/selfie.jpg"}])
        self.assertEqual(res_img["status"], "ready_for_analysis")
        self.assertEqual(res_img["input_mode"], "image")

        # Text / context input
        res_txt = plan_intake([{"type": "text_brief", "value": "AI 程序员，喜欢连帽衫"}])
        self.assertEqual(res_txt["status"], "ready_for_analysis")
        self.assertEqual(res_txt["input_mode"], "context_text")

        # Hybrid input
        res_hyb = plan_intake([
            {"type": "local_image", "value": "C:/selfie.jpg"},
            {"type": "text_brief", "value": "AI 程序员，喜欢连帽衫"},
        ])
        self.assertEqual(res_hyb["status"], "ready_for_analysis")
        self.assertEqual(res_hyb["input_mode"], "hybrid")

    def test_parse_overrides(self):
        codes = parse_design_overrides("选 A，换成 PG-06 韩漫时尚体，画风用 MS-32 盲盒")
        self.assertEqual(codes["person_form_id"], "PG-06")
        self.assertEqual(codes["render_style_id"], "MS-32")

    def test_person_form_library(self):
        errs = validate_person_form_library(PERSON_FORM_LIBRARY)
        self.assertEqual(errs, [])
        forms = load_person_form_library(PERSON_FORM_LIBRARY)
        self.assertGreaterEqual(len(forms), 24)
        self.assertIn("PG-01", forms)
        self.assertIn("PG-24", forms)

        preview_contract = __import__("yaml").safe_load(
            PERSON_FORM_LIBRARY.read_text(encoding="utf-8")
        )["preview_contract"]
        self.assertTrue(preview_contract["human_subject_rule"])
        self.assertTrue(preview_contract["diversity_contract"])
        
        pg01 = selected_person_form(PERSON_FORM_LIBRARY, "PG-01")
        self.assertEqual(pg01["name"], "Q版二头身盲盒体")
        self.assertEqual(pg01["head_ratio"], "2.0 头身")

    def test_style_library(self):
        errs = validate_style_library(STYLE_LIBRARY)
        self.assertEqual(errs, [])

    def test_library_preview_rebuild_contract(self):
        catalog_path = ROOT / "assets" / "qa" / "library-pilots" / "preview-prompt-catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(validate_catalog(catalog), [])
        self.assertEqual(validate_preview_libraries(), [])

    def test_delivery_links_are_html_only(self):
        links = re.findall(r"\]\(([^)]+)\)", build_post_delivery_message(ROOT))
        self.assertEqual(len(links), 2)
        self.assertTrue(all(link.rstrip(">/").endswith("index.html") for link in links))
        self.assertFalse(any(".yaml" in link.lower() for link in links))

    def test_director_plan_and_scoring(self):
        brief = {
            "character_persona": "AI 极客独立开发者",
            "project_context": "个人开源技术品牌",
            "personality": "专注、微拽、极客",
            "must_keep": ["黑框眼镜", "呆毛发型"],
            "must_avoid": ["幼态", "失去极客气质"],
            "requested_exaggeration": ["放大眼镜与发型辨识度"],
            "identity_lock": {
                "face_topology": "方圆脸，单眼皮，右眼角泪痣",
                "hair_silhouette": "蓬松微卷黑发，头顶一撮呆毛",
                "signature_outfit": "oversized 黑色极客连帽衫 + 经典球鞋",
                "body_demeanor": "双手插兜松弛站姿",
                "palette": ["深空灰", "荧光蓝点缀"],
            }
        }

        directions = [
            {
                "concept_mode": "signature-essence",
                "transformation_axes": ["silhouette_proportion"],
                "aspect_ratio": "1:1",
                "identity_anchors": ["方圆脸", "蓬松微卷黑发", "黑框眼镜", "右眼角泪痣"],
                "photo_attributes_released": ["现代连帽衫", "深空灰配色", "室内站姿"],
                "character_thesis": "以开源工作台为灵感的当代极客潮玩角色",
                "world_role": "独立开发者社区的工具造物者",
                "costume_system": "模块化连帽短外套与简洁工作裤",
                "silhouette_motif": "圆角方形工具盒般的上宽下稳轮廓",
                "palette_logic": "深空灰为主、荧光蓝仅作功能提示",
                "material_language": "哑光潮玩树脂与低调金属小件",
                "transformation_rationale": {
                    "方圆脸": "转译为圆角方形大头轮廓",
                    "蓬松微卷黑发": "转译为顶部上扬的块状发束",
                    "黑框眼镜": "转译为加宽的发光工具镜框",
                },
                "concept_rationale": "保持高辨识度极客形象，经典潮玩比例",
                "head_body_proportion": "3.0 头身街头潮玩比例",
                "silhouette_strategy": "宽大连帽衫配合标志性呆毛轮廓",
                "signature_feature": "极具辨识度的黑框极客眼镜与泪痣",
                "memory_hook": "头顶一撮灵动呆毛与微光黑框眼镜",
                "facial_expression_plan": "自信微笑，专注眼神",
                "outfit_styling_plan": "深空灰连帽衫，口袋露出荧光蓝线头",
                "anatomy_plan": "标准人体结构，每只手严格 5 指，对称双眼对焦",
                "difference_from_others": "兼顾萌感与极客专业度",
                "form_language": "PG-02 三头身街头潮玩体",
                "render_language": "MS-32 3D 盲盒棚拍",
                "integration_rationale": "将极客程序员特征完美融入 3 头身潮玩公仔中",
                "adaptation_decisions": ["适度放大手掌与球鞋体量", "强化发丝层次"],
                "person_form_id": "PG-02",
                "render_style_id": "MS-32",
                "scores": {
                    "character_relevance": 9,
                    "silhouette_recognition": 9,
                    "facial_memory_hook": 8,
                    "outfit_personality_alignment": 9,
                    "originality": 8,
                    "medium_fit": 9,
                }
            },
            {
                "concept_mode": "parallel-universe",
                "transformation_axes": ["wardrobe", "palette", "role_context"],
                "aspect_ratio": "2:3",
                "identity_anchors": ["方圆脸", "蓬松微卷黑发", "黑框眼镜", "右眼角泪痣"],
                "photo_attributes_released": ["现代连帽衫", "深空灰配色", "室内站姿"],
                "character_thesis": "在数据港口穿行的信号档案师",
                "world_role": "收集并修复失落数字记忆的档案师",
                "costume_system": "长短叠穿的信号披肩、轻量束腰和记录匣",
                "silhouette_motif": "修长竖向波形与翻卷披肩边缘",
                "palette_logic": "月白和墨蓝为基底，少量琥珀色信号点亮",
                "material_language": "半透明织物、磨砂金属和纸质标签纹理",
                "transformation_rationale": {
                    "方圆脸": "转译为安静克制的圆角面部块面",
                    "蓬松微卷黑发": "转译为像信号波形般后掠的发束",
                    "黑框眼镜": "转译为窄幅单片记录镜",
                },
                "concept_rationale": "高冷先锋极客，韩漫都市美型",
                "head_body_proportion": "7.0 头身修长超模比例",
                "silhouette_strategy": "修长大长腿与极简利落风衣剪影",
                "signature_feature": "冷峻金属细框眼镜与凌厉眼神",
                "memory_hook": "冷光细框眼镜与银灰色微翘短发",
                "facial_expression_plan": "高冷从容神情，清透眼神",
                "outfit_styling_plan": "剪裁利落的机能极客长风衣",
                "anatomy_plan": "修长九头身比例，严格 5 指手部关节，双眼对焦自然",
                "difference_from_others": "主打高冷帅气与高级感",
                "form_language": "PG-06 七头身韩漫美型时尚体",
                "render_language": "MS-34 韩漫高光美型",
                "integration_rationale": "将程序员升华为科技精英偶像",
                "adaptation_decisions": ["拉长双腿比例", "收紧腰线"],
                "person_form_id": "PG-06",
                "render_style_id": "MS-34",
                "scores": {
                    "character_relevance": 8,
                    "silhouette_recognition": 9,
                    "facial_memory_hook": 8,
                    "outfit_personality_alignment": 9,
                    "originality": 8,
                    "medium_fit": 9,
                }
            },
            {
                "concept_mode": "avant-garde-art",
                "transformation_axes": ["wardrobe", "era_world", "medium_material"],
                "aspect_ratio": "2:3",
                "identity_anchors": ["方圆脸", "蓬松微卷黑发", "黑框眼镜", "右眼角泪痣"],
                "photo_attributes_released": ["现代连帽衫", "深空灰配色", "室内站姿"],
                "character_thesis": "守护漂浮代码花园的纸甲引路人",
                "world_role": "在寓言式浮空花园中修补知识种子的引路人",
                "costume_system": "折纸般分层短甲、宽摆护片和软底旅靴",
                "silhouette_motif": "层叠叶片与向上生长的尖弧结构",
                "palette_logic": "苔绿、米白与朱砂红形成自然寓言配色",
                "material_language": "纤维纸雕、压纹布料与手工缝线质感",
                "transformation_rationale": {
                    "方圆脸": "转译为留白的圆角纸雕面部",
                    "蓬松微卷黑发": "转译为向上卷起的叶芽形发冠",
                    "右眼角泪痣": "转译为一枚极小的种子状面部标记",
                },
                "concept_rationale": "赛博机能探索者，厚重装甲质感",
                "head_body_proportion": "5.5 头身机能体块",
                "silhouette_strategy": "超大廓形机能外套与厚重战术靴",
                "signature_feature": "赛博发光目镜与多功能战术绑带",
                "memory_hook": "荧光发光战术目镜与厚重机能下盘",
                "facial_expression_plan": "坚毅专注眼神",
                "outfit_styling_plan": "多口袋战术机能外套与重型机能靴",
                "anatomy_plan": "扎实受力下盘，严格 5 指手部，肩颈连接坚实",
                "difference_from_others": "主打未来末世与强悍科技感",
                "form_language": "PG-13 机能装甲厚重体",
                "render_language": "MS-28 赛博荧光机能",
                "integration_rationale": "将代码开发者重构为赛博先锋战士",
                "adaptation_decisions": ["增厚肩胸装甲轮廓", "点亮荧光蓝灯带"],
                "person_form_id": "PG-13",
                "render_style_id": "MS-28",
                "scores": {
                    "character_relevance": 8,
                    "silhouette_recognition": 9,
                    "facial_memory_hook": 9,
                    "outfit_personality_alignment": 8,
                    "originality": 9,
                    "medium_fit": 9,
                }
            },
        ]

        forms = load_person_form_library(PERSON_FORM_LIBRARY)
        styles = {f"MS-{i:02d}" for i in range(1, 43)}
        plan = prepare_director_plan(brief, directions, forms.keys(), styles)
        self.assertEqual(plan["status"], "ready_for_generation")
        self.assertEqual(len(plan["directions"]), 3)

        too_similar = [dict(direction) for direction in directions]
        for field in ("world_role", "costume_system", "palette_logic"):
            too_similar[1][field] = directions[0][field]
        with self.assertRaisesRegex(ValueError, "at least three character-system fields"):
            prepare_director_plan(brief, too_similar, forms.keys(), styles)

        # Build prompt
        prompt = build_director_candidate_prompt(
            brief, plan["directions"][0], forms["PG-02"],
            {"medium": "3D 盲盒公仔", "line": "清晰分件线", "material": "哑光树脂", "color": "深灰与荧光蓝", "lighting": "影棚柔光", "background": "纯色米白底"}
        )
        self.assertIn("AI 极客独立开发者", prompt)
        self.assertIn("5 distinct fingers", prompt)
        self.assertIn("Composition: 1:1 canvas", prompt)
        self.assertIn("identity anchor, not a portrait replica", prompt)
        self.assertIn("Direction mode: signature-essence", prompt)
        self.assertIn("Bespoke Wardrobe & Costume Rule", prompt)
        self.assertIn("No Conservative Option Rule", prompt)
        self.assertIn("Complete character thesis:", prompt)
        self.assertIn("Released photo attributes", prompt)
        self.assertIn("High Artistry & Pure Stylized Character IP Rule", prompt)
        self.assertIn("Empty Hands & Zero Handheld Props Rule", prompt)
        self.assertIn("Negative Constraints:", prompt)
        self.assertIn("no handheld props", prompt.lower())
        self.assertIn("photo-realism", prompt.lower())

    def test_prop_sanitizer_and_revision_prompt(self):
        from character_director import sanitize_prop_descriptions
        self.assertEqual(sanitize_prop_descriptions("手持算力平板电脑"), "随身佩戴算力平板电脑配饰")
        self.assertEqual(sanitize_prop_descriptions("怀中抱着一只小天鹅"), "服饰带有一只小天鹅刺绣图纹")
        self.assertEqual(sanitize_prop_descriptions("双手插兜"), "双手插兜")

        # Test revision prompt has anti-realism and empty hands rules
        rev_prompt = build_holistic_revision_prompt(
            {"subject": "测试角色"},
            {"label": "A", "aspect_ratio": "2:3", "anatomy_plan": "标准5指"},
            "更酷一点"
        )
        self.assertIn("High Artistry & Pure Stylized Character IP Rule", rev_prompt)
        self.assertIn("Empty Hands & Zero Handheld Props Rule", rev_prompt)
        self.assertIn("Negative Constraints:", rev_prompt)

    def test_boundless_prompt_generation(self):
        # Test prompt builder works without PG/MS objects (pure AI artistry)
        brief = {
            "character_persona": "自由设计师",
            "project_context": "先锋IP设计",
            "personality": "冷静前卫",
            "inferred_preferences": "包豪斯极简",
            "must_keep": ["深邃眼神"],
            "requested_exaggeration": [],
            "identity_lock": {"face_topology": "清爽面容", "hair_silhouette": "短发"}
        }
        direction = {
            "label": "A",
            "tier": "气场觉醒",
            "concept_mode": "signature-essence",
            "aspect_ratio": "2:3",
            "transformation_axes": ["wardrobe"],
            "identity_anchors": ["深邃眼神"],
            "photo_attributes_released": ["日常便装"],
            "character_thesis": "包豪斯极简建筑师",
            "world_role": "数字游侠",
            "costume_system": "建筑感风衣",
            "silhouette_motif": "几何块面",
            "palette_logic": "冷石墨灰",
            "material_language": "细腻版画纸感",
            "transformation_rationale": {"深邃眼神": "几何化"},
            "concept_rationale": "纯自由原创",
            "silhouette_strategy": "修长7头身",
            "head_body_proportion": "7.0头身",
            "signature_feature": "极简无领风衣",
            "memory_hook": "冷银双向领针",
            "facial_expression_plan": "从容专注",
            "outfit_styling_plan": "极简风衣，双手放空",
            "anatomy_plan": "标准5指，正面站姿",
            "difference_from_others": "纯粹版画",
            "form_language": "包豪斯极简几何体态",
            "render_language": "现代数字版画插画",
            "integration_rationale": "理性格局与极简美学",
            "adaptation_decisions": ["自由设计"],
            "scores": {"character_relevance": 10, "silhouette_recognition": 10, "facial_memory_hook": 10, "outfit_personality_alignment": 10, "originality": 10, "medium_fit": 10}
        }
        prompt = build_director_candidate_prompt(brief, direction)
        self.assertIn("包豪斯极简几何体态", prompt)
        self.assertIn("现代数字版画插画", prompt)
        self.assertNotIn("Optional PG form transfer rule:", prompt)
        self.assertNotIn("Optional MS rendering fields:", prompt)

    def test_package_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pkg_path = create_package(tmpdir, "test-character")
            self.assertTrue((pkg_path / "manifest.json").is_file())
            self.assertTrue((pkg_path / "candidates").is_dir())

            # Put dummy 1x1 PNGs for A, B, C
            for lbl in ("A", "B", "C"):
                (pkg_path / "candidates" / f"{lbl}.png").write_bytes(ONE_BY_ONE_PNG)

            res = validate_package(pkg_path, strict_images=True)
            self.assertTrue(res["valid"])


if __name__ == "__main__":
    unittest.main()
