#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=========================================================================================
🕌 مصنع التاريخ الإسلامي الموثق والجدولة الذكية - الإصدار الإنتاجي (v3.0 Production)
File: run_islamic_shorts_v3_production.py
=========================================================================================
المزايا الهندسية المطبقة في الإصدار الإنتاجي (v3.0):
1. التدرج الآمن في التشغيل (Staged Execution Guardrails - القسم السابع والثامن):
   - الوضع الافتراضي الحالي هو `MODE = "SINGLE_TEST"` (ينتج ويفحص فيديو واحداً فقط بقصة جديدة غير مسبوقة: «مكتبة قرطبة المفقودة في عهد الخليفة الحكم المستنصر» دون رفع عشوائي).
   - يدعم أيضاً `MODE = "SINGLE_UPLOAD_TEST"` (اختبار رفع وجدولة فيديو واحد مع التحقق الفعلي من حالة الجدولة على يوتيوب) و `MODE = "DAILY_BATCH_10"` (الإنتاج اليومي لـ 10 فيديوهات بعد موافقتك).
2. التوثيق التاريخي الصارم (Documented Historical Encyclopedia - القسم الثاني):
   - كل حلقة مزودة بحقل `historical_metadata` يحدد الحدث، الحقبة، الشخصيات، الوقائع المتفق عليها، الروايات المختلف عليها عند المؤرخين (مثل تفاوت تقديرات عدد مجلدات مكتبة قرطبة)، وقائمة المصادر والمراجع التاريخية الموثقة التي تُدرج تلقائياً في وصف الفيديو وفي سجل المصادر (`historical_sources_registry.json`).
   - الإفصاح الصريح في الوصف عندما يتضمن الفيديو لوحات فنية استشراقية أو مشاهد توضيحية حتى لا تُعرض كصور فوتوغرافية من العصر القديم.
3. جودة المشاهد ومنع التكرار وحقوق الاستخدام (القسم الثالث):
   - ربط كل جملة من الجمل العشر بمشهد تاريخي مخصص (1:1 Blueprint) من Wikimedia Commons (Public Domain / CC-BY-SA مع حفظ الترخيص والمؤلف في التقرير).
   - فحص مزدوج ببصمة `SHA-256` وبصمة `64-bit Perceptual dHash` (`Hamming Distance <= 6`) عبر جميع الفيديوهات لمنع تكرار أي صورة بين الحلقات.
   - استهداف مدة مثالية لـ YouTube Shorts (`48–58 ثانية`) بإيقاع صوتي واضح ومشوق، مع كابشن عربي متزامن (`ASS`).
4. الجدولة المتتابعة بتوقيت مصر مع مراعاة التوقيت الصيفي والشتوي (القسم الرابع):
   - استخدام `zoneinfo.ZoneInfo("Africa/Cairo")` لحساب الساعة `7:30 مساءً` بتوقيت مصر بدقة تامة سواء في التوقيت الصيفي (`UTC+3`) أو التوقيت الشتوي (`UTC+2` ابتداءً من 30 أكتوبر).
   - فحص عدم التصادم عبر `production_schedule_ledger.json` + استعلام `youtube.videos().list` + ملف `last_scheduled_date_manuscripts.txt`، والتحقق الفعلي بعد الرفع من أن `status.privacyStatus == "private"` وأن `status.publishAt` يطابق الموعد المستهدف.
5. لوحة متابعة الأداء والإنتاج (Analytics & Production Dashboard - القسم السادس):
   - تحديث تلقائي لملفي `analytics_dashboard.json` و `analytics_dashboard.csv` لتسجيل كل فيديو، ومصادره، وموعد جدولته، وجلب إحصاءات المشاهدات والإعجابات من YouTube API عند توفر صلاحية القراءة.
=========================================================================================
"""

import os
import sys
import io
import re
import csv
import json
import time
import math
import wave
import hashlib
import subprocess
import urllib.parse
from datetime import datetime, date, time as dt_time, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Dict, List, Tuple, Optional, Any

def ensure_environment():
    """فحص وتثبيت الحزم الأساسية في Google Colab أو GitHub Actions دون المساس بأي ملفات."""
    try:
        import numpy
        import requests
        from PIL import Image
        import edge_tts
        from googleapiclient.discovery import build
    except ImportError:
        print("⏳ جاري تثبيت مكتبات المعالجة والاتصال الرسمية...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "edge-tts", "pillow", "numpy", "requests", "google-api-python-client", "google-auth-oauthlib"],
            check=False
        )

    font_paths = [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ]
    if not any(os.path.exists(p) for p in font_paths) and os.path.exists("/usr/bin/apt-get"):
        subprocess.run(["apt-get", "update", "-qq"], check=False)
        subprocess.run(["apt-get", "install", "-y", "-qq", "fonts-noto-core", "fonts-hosny-amiri", "ffmpeg"], check=False)

import numpy as np
import requests
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw

# =========================================================================================
# 1. إعدادات التشغيل الآمن والمسارات (Execution Mode & Non-Destructive Paths)
# =========================================================================================
# الأوضاع المتاحة:
# - "SINGLE_TEST"        : المرحلة الأولى (الافتراضية) - إنتاج وفحص فيديو واحد جديد دون رفعه إلى يوتيوب.
# - "SINGLE_UPLOAD_TEST" : المرحلة الثانية - إنتاج وفحص ورفع فيديو واحد مجدول والتحقق من جدولته فعلياً.
# - "DAILY_BATCH_10"     : المرحلة الإنتاجية الكاملة - إنتاج وجدولة 10 فيديوهات جديدة في المواعيد المتتالية.
MODE = os.environ.get("ISLAMIC_FACTORY_MODE", "SINGLE_TEST").strip()

IS_COLAB = os.path.exists("/content")
DRIVE_ROOT = "/content/drive/MyDrive" if IS_COLAB else os.path.abspath(".")

TEST_LAB_DIR = os.path.join(DRIVE_ROOT, "Islamic_Shorts_Test_Lab")
PROD_BANK_DIR = os.path.join(DRIVE_ROOT, "Shorts_Bank_Manuscripts")
SCENES_CACHE_DIR = os.path.join(TEST_LAB_DIR, "verified_scenes_cache_v3_clean")
REPORTS_DIR = os.path.join(TEST_LAB_DIR, "qa_reports")

VISUAL_REGISTRY_FILE = os.path.join(TEST_LAB_DIR, "visual_dedup_registry_v2_2.json")
LEGACY_TOPICS_FILE = os.path.join(DRIVE_ROOT, "used_topics_manuscripts.json")
LEGACY_LAST_DATE_FILE = os.path.join(DRIVE_ROOT, "last_scheduled_date_manuscripts.txt")

SOURCES_REGISTRY_FILE = os.path.join(TEST_LAB_DIR, "historical_sources_registry.json")
SCHEDULE_LEDGER_FILE = os.path.join(TEST_LAB_DIR, "production_schedule_ledger.json")
ANALYTICS_JSON_FILE = os.path.join(TEST_LAB_DIR, "analytics_dashboard.json")
ANALYTICS_CSV_FILE = os.path.join(TEST_LAB_DIR, "analytics_dashboard.csv")

FINAL_WIDTH = 2160
FINAL_HEIGHT = 3840
FINAL_FPS = 30

MIN_SOURCE_WIDTH = 540
MIN_SOURCE_HEIGHT = 540
MIN_LUMA_STANDARD = 22.0
MIN_LUMA_NIGHT = 14.0
MAX_LUMA_OVEREXPOSED = 242.0
MIN_CONTRAST_STD_STANDARD = 16.0
MIN_CONTRAST_STD_NIGHT = 12.0
MAX_DHASH_HAMMING_DISTANCE = 6

FORBIDDEN_TITLE_SUBSTRINGS = [
    ".pdf", ".djvu", ".stl", ".svg", "traffic", "highway", "automobile",
    "car ", "cars", "neon", "modern", "skyscraper", "bus ", "tram",
    "metro", "selfie", "tourist", "tanger", "morocco", "croisés", "crusader",
    "collage"
]

# =========================================================================================
# 2. قاعدة البيانات التاريخية الموثقة بالمصادر (Documented Historical Encyclopedia DB)
# =========================================================================================
DOCUMENTED_HISTORICAL_EPISODES: List[Dict[str, Any]] = [{'topic_id': 'cordoba_lost_library_v3',
  'legacy_id': 'cordoba_lost_library',
  'title': 'خزانة قرطبة العظمى: كيف جمعت الأندلس مئات آلاف المخطوطات في القرن العاشر؟ #التاريخ_الإسلامي #shorts',
  'historical_metadata': {'event_name': 'تأسيس وازدهار خزانة الكتب الكبرى في قرطبة في عهد الخليفة الأموي الحكم '
                                        'المستنصر بالله',
                          'historical_period': 'القرن الرابع الهجري / القرن العاشر الميلادي (فترة خلافة الحكم '
                                               'المستنصر: 350–366 هـ / 961–976 م)',
                          'key_figures': ['الخليفة الأموي الحكم المستنصر بالله (ت. 366 هـ / 976 م)',
                                          'العالِم الفلكي إبراهيم بن سعيد السهلي (صانع الإسطرلاب الأندلسي 459 هـ / '
                                          '1067 م)',
                                          'الجغرافي الشريف الإدريسي (صاحب نزهة المشتاق 548 هـ / 1154 م)'],
                          'verified_facts': ['أسس الخليفة الحكم المستنصر بالله في قرطبة خزانة كتب كبرى جمعت بين '
                                             'خزائن قصر الخلافة وتجليد المخطوطات وفهرستها.',
                                             'ضم فهرس الخزانة وحده أربعة وأربعين كراساً، في كل كراس عشرون ورقة تذكر '
                                             'أسماء الدواوين والكتب فقط.',
                                             'شهدت قرطبة في القرن العاشر الميلادي نهضة عمرانية وعلمية واسعة شملت '
                                             'الجامع الأعظم، مدينة الزهراء، وصناعة الإسطرلابات الدقيقة.'],
                          'historiographical_notes': 'تذكر الروايات التاريخية الكلاسيكية (مثل ابن حيان القرطبي وابن '
                                                     'خلدون والمقري) أن عدد مجلدات مكتبة الحكم المستنصر قُدّر بنحو '
                                                     '400,000 مجلد، بينما يشير بعض المؤرخين المعاصرين إلى أن هذا '
                                                     'الرقم يمثل ذروة تقديرات الفهارس الشاملة في العصر الأموي '
                                                     'مقارنةً بمكتبات الأديرة الأوروبية آنذاك التي لم تتجاوز بضع '
                                                     'مئات من المجلدات.',
                          'primary_and_secondary_sources': ['ابن الفرضي (ت. 403 هـ): تاريخ علماء الأندلس، تحقيق عزت '
                                                            'العطار الحسيني، القاهرة.',
                                                            'ابن خلدون (ت. 808 هـ): كتاب العبر وديوان المبتدأ '
                                                            'والخبر، دار الفكر، بيروت، ج4 (ذكر دولة بني أمية '
                                                            'بالأندلس وخزانة الحكم المستنصر).',
                                                            'أحمد بن محمد المقري التلمساني (ت. 1041 هـ): نفح الطيب '
                                                            'من غصن الأندلس الرطيب، تحقيق إحسان عباس، دار صادر، '
                                                            'بيروت، ج1.',
                                                            'المتحف الأثري الوطني في مدريد (Museo Arqueológico '
                                                            'Nacional): توثيق إسطرلاب إبراهيم بن سعيد السهلي المصنوع '
                                                            'سنة 459 هـ / 1067 م.'],
                          'visual_disclosure': 'المشاهد البصرية تعرض صوراً فوتوغرافية موثقة لمعالم قرطبة الباقية '
                                               '(الجامع الأعظم، القنطرة الرومانية-الأندلسية، مدينة الزهراء، ناعورة '
                                               'السانية/الألبولافيا) ومخطوطات وإسطرلابات أندلسية أصلية محفوظة في '
                                               'المتاحف العالمية (رخصة المشاع الإبداعي/الملكية العامة من ويكيميديا '
                                               'كومنز).'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة افتتاحية واسعة لأقواس جامع قرطبة الأعظم (Wide Establishing Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'في القرن العاشر الميلادي، كانت قرطبة عاصمة الأندلس تعيش ذروة نهضتها العلمية!',
              'caption_chunks': ['في القرن العاشر الميلادي:',
                                 'كانت قرطبة عاصمة الأندلس',
                                 'تعيش ذروة نهضتها العلمية!'],
              'wikimedia_exact_files': ['File:Mosque of Cordoba.jpg',
                                        'File:Great Mosque of Cordoba, interior, 8th - 10th centuries (38) '
                                        '(29721130342).jpg'],
              'wikimedia_queries': ['Mosque of Cordoba interior arches', 'Mezquita de Cordoba columns']},
             {'scene_num': 2,
              'shot_type': 'لقطة واسعة لقنطرة قرطبة التاريخية على نهر الوادي الكبير (Wide River Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'فعلى ضفاف الوادي الكبير، تحولت المدينة إلى قبلة للعلماء والوراقين.',
              'caption_chunks': ['على ضفاف نهر الوادي الكبير:',
                                 'تحولت قرطبة إلى قبلة للعلماء',
                                 'والوراقين من أنحاء العالم!'],
              'wikimedia_exact_files': ['File:Puente Romano of Córdoba Spain.jpg',
                                        'File:Puente romano durante su restauración (Córdoba, Spain).jpg'],
              'wikimedia_queries': ['Puente Romano of Cordoba Spain', 'Roman bridge Cordoba Guadalquivir']},
             {'scene_num': 3,
              'shot_type': 'لقطة معمارية لأروقة مدينة الزهراء الملكية (Architectural Portico Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي عام ثلاثمئة وخمسين للهجرة، أسس الخليفة الحكم المستنصر أعظم خزانة كتب في الغرب '
                                 'الإسلامي.',
              'caption_chunks': ['في سنة ٣٥٠ هـ (٩٦١ م):',
                                 'أسس الخليفة الحكم المستنصر',
                                 'أعظم خزانة كتب في الغرب الإسلامي!'],
              'wikimedia_exact_files': ['File:Pórtico de Medina Azahara (Córdoba, Spain).jpg',
                                        'File:Medina Azahara - Conjunto Arqueológico Madinat al-Zahra, Cordoba '
                                        '(26959503737).jpg'],
              'wikimedia_queries': ['Portico de Medina Azahara Cordoba', 'Madinat al-Zahra arches']},
             {'scene_num': 4,
              'shot_type': 'لقطة قريبة للزخارف الحجرية والنقوش الأندلسية في مدينة الزهراء (Close-Up Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'أرسل وكلاءه إلى بغداد ودمشق والقاهرة لجمع أندر المؤلفات واستنساخها.',
              'caption_chunks': ['أرسل الخليفة وكلاءه إلى', 'بغداد والقاهرة ودمشق', 'لجمع أندر المؤلفات واستنساخها!'],
              'wikimedia_exact_files': ['File:Decoración de Medina Azahara (Córdoba, España).jpg',
                                        'File:Interior de la mezquita de Córdoba (David Roberts).jpg'],
              'wikimedia_queries': ['Decoracion de Medina Azahara Cordoba', 'Madinat al-Zahra relief']},
             {'scene_num': 5,
              'shot_type': 'لقطة لمخطوطة أندلسية مذهبة محفوظة في متحف المتروبوليتان (Manuscript Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ويوثق ابن خلدون والمقري أن فهارس العناوين وحدها بلغت أربعة وأربعين كراساً!',
              'caption_chunks': ['يوثق ابن خلدون والمقري:',
                                 'أن فهارس العناوين بلغت ٤٤ كراساً',
                                 'لـمئات آلاف المجلدات!'],
              'wikimedia_exact_files': ["File:Bifolium from the Andalusian Pink Qur'an MET DP-14019-001.jpg",
                                        "File:Bifolium from a Qur'an Manuscript MET 38002.jpg"],
              'wikimedia_queries': ['Bifolium from the Andalusian Pink Quran MET', 'Andalusian manuscript MET']},
             {'scene_num': 6,
              'shot_type': 'لقطة قريبة لإسطرلاب إبراهيم بن سعيد السهلي الأندلسي 1067م (Scientific Instrument Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'أثمرت هذه الخزائن نهضة علمية أنتجت أدق الإسطرلابات الفلكية ومؤلفات الطب '
                                 'والرياضيات.',
              'caption_chunks': ['أثمرت هذه الخزائن نهضة علمية',
                                 'أنتجت أدق الإسطرلابات الفلكية',
                                 'ومؤلفات الطب والرياضيات!'],
              'wikimedia_exact_files': ['File:Astrolabio (16787706916).jpg',
                                        'File:A drawing of an astrolabe Wellcome L0041186.jpg'],
              'wikimedia_queries': ['Astrolabio 16787706916', 'Al-Sahli astrolabe Madrid']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمخطوطة جغرافية عربية للشريف الإدريسي (Cartography & Science Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ومن هذا التراث الأندلسي خرجت خرائط الجغرافيين التي قصدها طلاب العلم من أوروبا.',
              'caption_chunks': ['ومن هذا التراث العلمي الأندلسي:',
                                 'خرجت أدق الخرائط الجغرافية',
                                 'التي قصدها طلاب العلم من أوروبا!'],
              'wikimedia_exact_files': ['File:TabulaRogeriana - map of Brittany in Arabic.jpg',
                                        'File:Koran, Illuminated incipit page with headpiece, Walters Manuscript '
                                        'W.556, fol. 4b (4690325429).jpg'],
              'wikimedia_queries': ['TabulaRogeriana map in Arabic', 'Al-Idrisi map manuscript']},
             {'scene_num': 8,
              'shot_type': 'لقطة لمحراب جامع قرطبة المزخرف بالفسيفساء الذهبية (Mihrab Architecture Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وكتب الخليفة الحكم المستنصر بخط يده حواشي وتدقيقات على كثير من مخطوطاتها.',
              'caption_chunks': ['كتب الخليفة الحكم المستنصر',
                                 'بخط يده حواشي وتدقيقات',
                                 'على كثير من تلك المخطوطات!'],
              'wikimedia_exact_files': ['File:Mihrab de la mezquita de Córdoba (17060237467).jpg',
                                        'File:Mihrab - Mosque of Córdoba.jpg'],
              'wikimedia_queries': ['Mihrab de la mezquita de Cordoba', 'Mihrab Mosque of Cordoba']},
             {'scene_num': 9,
              'shot_type': 'لقطة لفناء النارنج ومئذنة جامع قرطبة التاريخي (Courtyard Historical Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن الفتن والصراعات اللاحقة أدت إلى تفرق كنوز الخزانة وضياع معظمها.',
              'caption_chunks': ['لكن الفتن والصراعات اللاحقة', 'أدت إلى تفرق كنوز الخزانة', 'وضياع جزء كبير منها!'],
              'wikimedia_exact_files': ['File:Patio de los Naranjos - La Mezquita - Córdoba.JPG',
                                        'File:Vista al Patio de los Naranjos (Mezquita-Catedral de Córdoba).JPG'],
              'wikimedia_queries': ['Patio de los Naranjos La Mezquita Cordoba', 'Courtyard of the Oranges Cordoba']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لناعورة قرطبة التاريخية (الألبولافيا) على النهر (Historical Finale Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ورغم ذلك بقيت شواهد قرطبة منارة خالدة في تاريخ الحضارة! اشترك الآن.',
              'caption_chunks': ['بقيت شواهد قرطبة وعلمائها',
                                 'منارة خالدة في تاريخ الحضارة!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': ['File:Molino de la Albolafia (Córdoba, Spain).jpg',
                                        'File:Molino de la Albolafia (Córdoba, España).jpg'],
              'wikimedia_queries': ['Molino de la Albolafia Cordoba', 'Albolafia mill Cordoba']}]},
 {'topic_id': 'yarmouk_khaled_v3',
  'legacy_id': 'yarmouk_khaled',
  'title': 'معركة اليرموك (١٥ هـ): كيف أسقط تكتيك خالد بن الوليد جيش الروم؟ #مخطوطات_منسية #التاريخ_الإسلامي #shorts',
  'historical_metadata': {'event_name': 'معركة اليرموك الفاصلة بين جيش المسلمين وجيش الإمبراطورية البيزنطية',
                          'historical_period': 'رجب سنة 15 هـ / أغسطس 636 م (في عهد الخليفة الراشد عمر بن الخطاب رضي '
                                               'الله عنه)',
                          'key_figures': ['سيف الله المسلول خالد بن الوليد (قائد التكتيك العسكري العام)',
                                          'أبو عبيدة عامر بن الجراح (أمين الأمة وقائد الجيوش)',
                                          'الإمبراطور البيزنطي هرقل (Heraclius)',
                                          'القائد البيزنطي فاهان وباهان (Vahan)'],
                          'verified_facts': ['وقعت المعركة قرب نهر اليرموك جنوب سهل حوران على الحدود السورية '
                                             'الأردنية الحالية.',
                                             'قسّم خالد بن الوليد الجيش الإسلامي إلى كراديس (كتائب متحركة) وفصل بين '
                                             'فرسان الروم ومشاتهم.',
                                             'قاد خالد سلاح الفرسان الخفيف في مناورة تطويق سريعة قطعت خط رجعة الجيش '
                                             'البيزنطي عند وادي الرقاد.',
                                             'حسمت المعركة مصير بلاد الشام كاملة وأنهت الوجود البيزنطي فيها للأبد.'],
                          'historiographical_notes': 'تختلف تقديرات المؤرخين الكلاسيكيين (كالطبري والبلاذري وابن '
                                                     'كثير) مع المؤرخين البيزنطيين المعاصرين للحدث (مثل ثيوفانيس) في '
                                                     'الأعداد الدقيقة للجيشين؛ حيث قدرت الروايات الإسلامية جيش الروم '
                                                     'بأكثر من 100 إلى 200 ألف مقابل نحو 30 إلى 40 ألف للمسلمين، '
                                                     'بينما يرجح المؤرخون المعاصرون أن جيش الروم كان بين 40 و80 '
                                                     'ألفاً وجيش المسلمين بين 25 و40 ألفاً، مع الإجماع الكامل على '
                                                     'التفوق العددي للروم والعبقرية التكتيكية لخالد بن الوليد.',
                          'primary_and_secondary_sources': ['محمد بن جرير الطبري (ت. 310 هـ): تاريخ الرسل والملوك، '
                                                            'دار المعارف، القاهرة، أحداث سنة 15 هـ.',
                                                            'أحمد بن يحيى البلاذري (ت. 279 هـ): فتوح البلدان، دار '
                                                            'ومكتبة الهلال، بيروت (فتح الشام ومعركة اليرموك).',
                                                            'ابن كثير (ت. 774 هـ): البداية والنهاية، دار إحياء '
                                                            'التراث العربي، بيروت، ج7.',
                                                            'A.I. Akram (1970): The Sword of Allah: Khalid bin '
                                                            'Al-Waleed, National Publishing House, Rawalpindi.'],
                          'visual_disclosure': 'المشاهد البصرية تعرض خرائط جغرافية موثقة لوادي اليرموك ووادي الرقاد، '
                                               'وآثار المدن الرومانية المحصنة في الشام (بصرى الشام وأفاميا)، وسيوف '
                                               'وخوذ إسلامية وبيزنطية أصلية من متاحف الآثار العالمية (رخصة المشاع '
                                               'الإبداعي/الملكية العامة من ويكيميديا كومنز).'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة افتتاحية واسعة لسهول حوران وتلال اليرموك (Wide Establishing Landscape Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'في صيف عام خمسة عشر للهجرة، احتشد في وادي اليرموك أضخم جيش عبأته الإمبراطورية '
                                 'البيزنطية لاستعادة بلاد الشام!',
              'caption_chunks': ['في صيف عام ١٥ هـ (٦٣٦ م):',
                                 'احتشد في وادي اليرموك أضخم جيش',
                                 'عبأته الإمبراطورية البيزنطية!'],
              'wikimedia_exact_files': ['File:Syrie, Gouvernorat de Deraa, cascades et rivière Yarmouk à Tell '
                                        'Chéhab, vue aérienne oblique (MédiHAL 2505702).jpg',
                                        'File:Levant 06-Yarmukh-River (FL155317995 2369583).jpg'],
              'wikimedia_queries': ['Yarmouk River valley Syria', 'Tell Chehab Yarmouk']},
             {'scene_num': 2,
              'shot_type': 'لقطة خريطة تكتيكية عسكرية للجولان ونهر اليرموك (Tactical Battle Map Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'كان الروم متفوقين في العدد والعتاد الثقيل، وظن قادتهم أن حسم المعركة لن يستغرق سوى '
                                 'ساعات معدودة.',
              'caption_chunks': ['تفوق الروم في العدد والعتاد،', 'وظن قادتهم أن حسم المعركة', 'لن يستغرق سوى ساعات!'],
              'wikimedia_exact_files': ['File:Battle of Yarmouk Day Two.svg',
                                        'File:Byzantine empire 1265 1355 shepherd.jpg'],
              'wikimedia_queries': ['Battle of Yarmouk map', 'Byzantine Empire Syria map']},
             {'scene_num': 3,
              'shot_type': 'لقطة معمارية لآثار الحصون الرومانية في بصرى الشام (Ancient Fortification Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن سيف الله المسلول خالد بن الوليد، أدرك بعبقريته العسكرية طبيعة الأرض الوعرة '
                                 'ومفاتيحها الجغرافية.',
              'caption_chunks': ['لكن خالد بن الوليد', 'أدرك بعبقريته العسكرية', 'طبيعة الأرض ومفاتيحها الجغرافية!'],
              'wikimedia_exact_files': ['File:Bosra pano Syria.jpg', 'File:Bosra, theatre.jpg'],
              'wikimedia_queries': ['Bosra ruins Syria', 'Ancient City of Bosra']},
             {'scene_num': 4,
              'shot_type': 'لقطة لتكتيك الكراديس والصفوف الدفاعية (Military Formation Tactical Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'قسّم خالد جيش المسلمين إلى ستة وثلاثين كردوساً متحركاً لامتصاص الصدمات الأولى '
                                 'وثبات خطوط المشاة.',
              'caption_chunks': ['قسّم الجيش إلى ٣٦ كردوساً متحركاً', 'لامتصاص الصدمات الأولى', 'وثبات خطوط المشاة!'],
              'wikimedia_exact_files': ['File:Apamea 01.jpg', 'File:Apamea (6362535167).jpg'],
              'wikimedia_queries': ['Apamea Syria colonnade', 'Ancient Roman Syria ruins']},
             {'scene_num': 5,
              'shot_type': 'لقطة متوسطة للأسلحة والسيوف الفولاذية القديمة (Ancient Weapons Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وعلى مدى ستة أيام متواصلة من القتال الشرس، صمد المسلمون أمام هجمات الفرسان '
                                 'البيزنطيين المتكررة.',
              'caption_chunks': ['وعلى مدى ٦ أيام متواصلة،', 'صمد المسلمون بصلابة', 'أمام هجمات الفرسان المتكررة!'],
              'wikimedia_exact_files': ['File:Imperial Armoury Topkapi Istanbul (19).JPG',
                                        'File:Fatih Sultan-Schwert.jpg'],
              'wikimedia_queries': ['Topkapi sword armor', 'Ancient Islamic weapons Topkapi']},
             {'scene_num': 6,
              'shot_type': 'لقطة حركية لمناورة الفرسان السريعة (Cavalry Flanking Maneuver Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي اليوم الحاسم، استغل خالد هبوب عاصفة رملية في وجوه الروم، فشن هجوماً كاسحاً '
                                 'بسلاح الفرسان الخفيف!',
              'caption_chunks': ['وفي اليوم السادس الحاسم:',
                                 'شن خالد هجوماً مباغتاً بسلاح الفرسان',
                                 'فصل به خيالة الروم عن مشاتهم!'],
              'wikimedia_exact_files': ['File:Fausto Zonaro - The Ottoman Fleet Passing Over Land.jpg',
                                        'File:Conquest of Constantinople, Zonaro.jpg'],
              'wikimedia_queries': ['Fausto Zonaro cavalry', 'Ancient cavalry battle painting']},
             {'scene_num': 7,
              'shot_type': 'لقطة عميقة لمنحدرات وادي الرقاد الصخرية السحيقة (Canyon Ambush Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'أرسل خالد فرقة فرسان بقيادة ضرار بن الأزور ليلاً للسيطرة على الجسر الوحيد فوق وادي '
                                 'الرقاد السحيق.',
              'caption_chunks': ['أرسل فرقة فرسان ليلاً', 'للسيطرة على الجسر الوحيد', 'فوق مضيق وادي الرقاد السحيق!'],
              'wikimedia_exact_files': ['File:Syrie, Gouvernorat de Deraa, cascades et rivière Yarmouk à Tell '
                                        'Chéhab, vue aérienne oblique (MédiHAL 2505702).jpg',
                                        'File:Levant 06-Yarmukh-River (FL155317995 2369583).jpg'],
              'wikimedia_queries': ['Yarmouk gorge canyon', 'Wadi Raqqad canyon Syria']},
             {'scene_num': 8,
              'shot_type': 'لقطة تطويق وإحكام الكماشة العسكرية (Encirclement Tactical Impact Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وجد الجيش البيزنطي نفسه محاصراً بين هجوم الفرسان من الأمام والهاوية الصخرية من '
                                 'الخلف!',
              'caption_chunks': ['وجد الروم أنفسهم في كماشة محكمة:',
                                 'هجوم الفرسان من الأمام',
                                 'والهاوية الصخرية من الخلف!'],
              'wikimedia_exact_files': ['File:A portion of Panorama 1453 siege scene.jpg',
                                        'File:Belagerung Konstantinopels.jpg'],
              'wikimedia_queries': ['Panorama 1453 siege scene', 'Battle encirclement painting']},
             {'scene_num': 9,
              'shot_type': 'لقطة ذروة النصر التاريخي وسقوط السيطرة البيزنطية (Historical Climax Victory Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'انهار الجيش البيزنطي بالكامل، لتسقط بذلك أسطورة القوة التي لا تقهر وتفتح أبواب '
                                 'الشام للأبد.',
              'caption_chunks': ['انهار الجيش البيزنطي بالكامل،',
                                 'وانفتحت أبواب دمشق وبيت المقدس',
                                 'أمام الفتح الإسلامي للأبد!'],
              'wikimedia_exact_files': ['File:Zonaro GatesofConst.jpg',
                                        'File:Benjamin-Constant-The Entry of Mahomet II into '
                                        'Constantinople-1876.jpg'],
              'wikimedia_queries': ['Zonaro GatesofConst', 'Historical victory entry painting']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لآثار دمشق وبوابة القدس التاريخية (Historical Documentary Finale Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'سطر خالد بن الوليد أعظم ملحمة تكتيكية في تاريخ الحروب القديمة! اشترك في القناة '
                                 'لمزيد من بطولات التاريخ.',
              'caption_chunks': ['ملحمة عسكرية عبقرية',
                                 'غيّرت تاريخ الشرق إلى الأبد!',
                                 'اشترك الآن في مخطوطات منسية!'],
              'wikimedia_exact_files': ['File:Hagia Sophia Mars 2013.jpg',
                                        'File:Mihrab de la mezquita de Córdoba (17060237467).jpg'],
              'wikimedia_queries': ['Damascus Gate ancient Jerusalem', 'Islamic historical landmark']}]},
 {'topic_id': 'ain_jalut_mongols_v3',
  'legacy_id': 'ain_jalut_mongols',
  'title': 'معركة عين جالوت (٦٥٨ هـ): كيف كسر سيف الدين قطز وبيبرس أسطورة التتار؟ #مخطوطات_منسية #التاريخ_الإسلامي '
           '#shorts',
  'historical_metadata': {'event_name': 'معركة عين جالوت الفاصلة بين المماليك وجيش إمبراطورية المغول',
                          'historical_period': '25 رمضان 658 هـ / 3 سبتمبر 1260 م (في عهد السلطان المظفر سيف الدين '
                                               'قطز)',
                          'key_figures': ['السلطان سيف الدين قطز (سلطان مصر وقائد الجيش)',
                                          'الأمير ركن الدين بيبرس البندقداري (قائد الطليعة والكمين)',
                                          'كتبغا نوين (قائد جيش المغول في الشام)',
                                          'هولاكو خان (مؤسس الدولة الإلخانية)'],
                          'verified_facts': ['وقعت المعركة في سهل عين جالوت بين بيسان وجنين في فلسطين.',
                                             'قاد بيبرس كميناً حربياً بالتظاهر بالانسحاب لاستدراج القوات المغولية '
                                             'إلى قلب الوادي المحاط بالتلال.',
                                             "ألقى قطز خوذته وصاح: 'وا إسلاماه!' وقاد الهجوم المضاد الحاسم الذي أدى "
                                             'لمقتل كتبغا وهزيمة المغول التامة.',
                                             'أنقذت المعركة مصر وشمال إفريقيا وبقية العالم الإسلامي من مصير سقوط '
                                             'بغداد (656 هـ).'],
                          'historiographical_notes': 'تجمع المصادر التاريخية (كالذهبي وابن تغري بردي وابن كثير '
                                                     'والمقريزي) على أن عين جالوت كانت أول هزيمة ساحقة لجيش المغول '
                                                     'في معركة ميدانية مفتوحة منذ انطلاق فتوحات جنكيز خان، حيث أثبت '
                                                     'المماليك قدرتهم على مواجهة تكتيكات الخيالة المغولية واستخدام '
                                                     'نفس أسلحتهم وقوسهم المركب بتنظيم دفاعي وهجومي محكم.',
                          'primary_and_secondary_sources': ['تقي الدين المقريزي (ت. 845 هـ): السلوك لمعرفة دول '
                                                            'الملوك، دار الكتب العلمية، بيروت، ج1.',
                                                            'شمس الدين الذهبي (ت. 748 هـ): تاريخ الإسلام ووفيات '
                                                            'المشاهير والأعلام، دار الغرب الإسلامي، أحداث سنة 658 '
                                                            'هـ.',
                                                            'جمال الدين ابن تغري بردي (ت. 874 هـ): النجوم الزاهرة في '
                                                            'ملوك مصر والقاهرة، الهيئة المصرية العامة للكتاب، ج7.',
                                                            'David Ayalon (1977): Studies on the Mamluks of Egypt, '
                                                            'Variorum Reprints, London.'],
                          'visual_disclosure': 'المشاهد البصرية تعرض مناظر موثقة لسهل عين جالوت وسلسلة جبال فلسطين، '
                                               'وقلعة صلاح الدين بالقاهرة، وسيوف ودروع ومخطوطات الفروسية المملوكية '
                                               'الأصلية المحفوظة في المتاحف التراثية (رخصة المشاع الإبداعي من '
                                               'ويكيميديا كومنز).'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة افتتاحية واسعة لسهول عين جالوت الخضراء (Wide Valley Establishing Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'في الخامس والعشرين من رمضان عام ستمئة وثمانية وخمسين للهجرة، كان مصير العالم '
                                 'الإسلامي كله معلقاً في سهل عين جالوت!',
              'caption_chunks': ['٢٥ رمضان ٦٥٨ هـ (١٢٦٠ م):',
                                 'كان مصير العالم الإسلامي معلقاً',
                                 'في سهل عين جالوت بفلسطين!'],
              'wikimedia_exact_files': ['File:Valley of Jezreel (Israel).jpg', 'File:Jezreel Valley 1.jpg'],
              'wikimedia_queries': ['Valley of Jezreel Israel', 'Jezreel Valley landscape']},
             {'scene_num': 2,
              'shot_type': 'لقطة معمارية لأسوار قلعة القاهرة التاريخية (Mamluk Citadel Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'بعد سقوط بغداد واجتياح مدن الشام، اعتقد الجميع أن جيوش المغول قوة لا يمكن لأي أمة '
                                 'على وجه الأرض إيقافها.',
              'caption_chunks': ['بعد سقوط بغداد ودمشق،', 'ظن العالم أن جيش المغول', 'قوة مستحيل قهرها!'],
              'wikimedia_exact_files': ['File:Cairo Citadel (Egypt).jpg', 'File:Saladin Citadel of Cairo.jpg'],
              'wikimedia_queries': ['Cairo Citadel Egypt', 'Saladin Citadel fortress']},
             {'scene_num': 3,
              'shot_type': 'لقطة متوسطة لسيوف وخوذ المماليك في المتحف (Mamluk Weapons Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن سلطان مصر سيف الدين قطز، رفض الاستسلام وقرر الخروج لملاقاتهم في أرض المعركة '
                                 'بدلاً من انتظار الحصار.',
              'caption_chunks': ['لكن السلطان سيف الدين قطز', 'رفض التهديد والاستسلام', 'وقرر خوض المعركة الفاصلة!'],
              'wikimedia_exact_files': ['File:Imperial Armoury Topkapi Istanbul (19).JPG',
                                        'File:Fatih Sultan-Schwert.jpg'],
              'wikimedia_queries': ['Mamluk sword armor', 'Topkapi palace arms']},
             {'scene_num': 4,
              'shot_type': 'لقطة لتكتيك الكمين الحربي بين التلال (Tactical Valley Ambush Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وضع القائد ركن الدين بيبرس خطة عبقرية؛ حيث تقدم بطليعة الجيش وتظاهر بالانكسار '
                                 'والانسحاب السريع.',
              'caption_chunks': ['تقدم القائد ركن الدين بيبرس',
                                 'بطليعة الجيش وتظاهر بالانسحاب',
                                 'لاستدراج المغول إلى المضيق!'],
              'wikimedia_exact_files': ['File:Apamea 01.jpg', 'File:Apamea (6362535167).jpg'],
              'wikimedia_queries': ['Ancient Syria valley hills', 'Apamea landscape']},
             {'scene_num': 5,
              'shot_type': 'لقطة لمخطوطة الفروسية والقتال المملوكية (Mamluk Furusiyya Manuscript Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'اندفع القائد المغولي كتبغا بكل ثقله خلف الطليعة، متوهماً أن الجيش المصري قد فر من '
                                 'أمامه.',
              'caption_chunks': ['اندفع جيش التتار بكل ثقله', 'خلف الطليعة المنسحبة', 'ظناً منهم أن النصر قد حسم!'],
              'wikimedia_exact_files': ["File:Bifolium from the Andalusian Pink Qur'an MET DP-14019-001.jpg",
                                        'File:Koran, Illuminated incipit page with headpiece, Walters Manuscript '
                                        'W.556, fol. 4b (4690325429).jpg'],
              'wikimedia_queries': ['Mamluk furusiyya manuscript', 'Islamic manuscript warriors']},
             {'scene_num': 6,
              'shot_type': 'لقطة ذروة النداء التاريخي واشتعال القتال (Climax Battle Cry Shot)',
              'is_night_scene': False,
              'arabic_sentence': "وفور دخولهم الوادي، ألقى قطز خوذته على الأرض وصرخ بصوته المزلزل: 'وا إسلاماه!' "
                                 'وهجم بنفسه في قلب المعركة.',
              'caption_chunks': ['وفجأة ألقى قطز خوذته وصرخ:', '«وا إسلاماه!»', 'وهجم بنفسه في قلب الميدان!'],
              'wikimedia_exact_files': ['File:A portion of Panorama 1453 siege scene.jpg',
                                        'File:Belagerung Konstantinopels.jpg'],
              'wikimedia_queries': ['Panorama 1453 battle', 'Epic battle scene painting']},
             {'scene_num': 7,
              'shot_type': 'لقطة هبوط قوات الدعم من قمم الجبال (Mountain Cavalry Charge Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'انقضت قوات الكمين المخبأة خلف التلال كالسيل الجارف، وأطبقت على المغول من كل اتجاه '
                                 'في حصار محكم.',
              'caption_chunks': ['انقضت قوات الكمين من الجبال',
                                 'كالسيل الجارف، وأطبقت الحصار',
                                 'على جيش المغول من كل اتجاه!'],
              'wikimedia_exact_files': ['File:Fausto Zonaro - The Ottoman Fleet Passing Over Land.jpg',
                                        'File:Conquest of Constantinople, Zonaro.jpg'],
              'wikimedia_queries': ['Fausto Zonaro cavalry', 'Battle charge painting']},
             {'scene_num': 8,
              'shot_type': 'لقطة انهيار وسقوط قادة الغزاة (Collapse of Mongol Vanguard Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'قُتل القائد كتبغا نوين وتشتت صفوف جيشه، وكانت تلك أول هزيمة ساحقة للمغول في معركة '
                                 'ميدانية مفتوحة!',
              'caption_chunks': ['سقط القائد كتبغا صريعاً،',
                                 'وتحطمت أسطورة الجيش الذي لا يقهر',
                                 'في أول هزيمة ساحقة في تاريخهم!'],
              'wikimedia_exact_files': ['File:Zonaro GatesofConst.jpg',
                                        'File:Benjamin-Constant-The Entry of Mahomet II into '
                                        'Constantinople-1876.jpg'],
              'wikimedia_queries': ['Historical battlefield victory', 'Zonaro GatesofConst']},
             {'scene_num': 9,
              'shot_type': 'لقطة النصر العظيم وحماية الأمة (Monumental Impact Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'أنقذت عين جالوت العالم الإسلامي من الإبادة، وحمت مراكز الحضارة والعلوم في مصر '
                                 'والمغرب من الاندثار.',
              'caption_chunks': ['أنقذت عين جالوت الأمة من الإبادة،',
                                 'وحمت مراكز الحضارة والعلوم',
                                 'في مصر والمغرب من الاندثار!'],
              'wikimedia_exact_files': ['File:Cairo Citadel (Egypt).jpg', 'File:Saladin Citadel of Cairo.jpg'],
              'wikimedia_queries': ['Cairo Citadel fortress', 'Saladin Citadel']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لرايات النصر الأندلسية والإسلامية (Historic Finale Standard Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'يوم سطره التاريخ بمداد من شجاعة وتضحية لا تُنسى! اشترك في قناة مخطوطات منسية لمزيد '
                                 'من الحقائق الموثقة.',
              'caption_chunks': ['يوم سطره التاريخ بمداد من شجاعة!',
                                 'اشترك الآن في مخطوطات منسية',
                                 'لمزيد من بطولات التاريخ الموثق!'],
              'wikimedia_exact_files': ['File:Mosque of Cordoba.jpg', 'File:Hagia Sophia Mars 2013.jpg'],
              'wikimedia_queries': ['Islamic civilization heritage', 'Mosque of Cordoba']}]},
 {'historical_metadata': {'event_name': 'معركة حطين الفاصلة وتحرير بيت المقدس',
                          'historical_period': '24 ربيع الثاني 583 هـ / 4 يوليو 1187 م (عهد السلطان الناصر صلاح '
                                               'الدين الأيوبي)',
                          'historiographical_notes': 'توثق المصادر المعاصرة للحدث ككتاب الروضتين لأبي شامة والنوادر '
                                                     'السلطانية لابن شداد التفاصيل الدقيقة لإدارة صلاح الدين '
                                                     'اللوجستية للمياه وتكتيك الحصار الناري.',
                          'key_figures': ['السلطان الناصر صلاح الدين الأيوبي',
                                          'الملك غي دي لوزينيان (ملك مملكة بيت المقدس الصليبية)',
                                          'رينالد دي شاتيون (أرناط حاكم الكرك)',
                                          'ريموند الثالث (أمير طرابلس)'],
                          'primary_and_secondary_sources': ['بهاء الدين بن شداد (ت. 632 هـ): النوادر السلطانية '
                                                            'والمحاسن اليوسفية، تحقيق جمال الدين الشيال، القاهرة.',
                                                            'ابن الأثير (ت. 630 هـ): الكامل في التاريخ، دار صادر، '
                                                            'بيروت، أحداث سنة 583 هـ.',
                                                            'أبو شامة المقدسي (ت. 665 هـ): الروضتين في أخبار '
                                                            'الدولتين النورية والصلاحية، القاهرة.'],
                          'verified_facts': ['استدرج صلاح الدين الجيش الصليبي إلى هضبة حطين الجافة بعيداً عن مصادر '
                                             'المياه في طبريا في عز حرارة الصيف.',
                                             'أشعل المسلمون النيران في الأعشاب الجافة في اتجاه الرياح فحاصرتهم '
                                             'النيران والدخان والعطش الشديد.',
                                             'سقطت خيمة ملك الصليبيين وأُسر كبار قادتهم، مما مهد لفتح القدس في 27 '
                                             'رجب 583 هـ دون إراقة دماء المدنيين.'],
                          'visual_disclosure': 'المشاهد تعرض لوحات تاريخية ومخطوطات أيوبية وصوراً فوتوغرافية لمعالم '
                                               'قرون حطين والقدس الشريف المحفوظة في المتاحف والمكتبات العالمية تحت '
                                               'رخص الملكية العامة والمشاع الإبداعي.'},
  'legacy_id': 'hattin_saladin',
  'scenes': [{'arabic_sentence': 'في عز حرارة يوليو سنة ألف ومئة وسبعة وثمانين ميلادية، وقع أعظم كمين في تاريخ '
                                 'الحروب الصليبية!',
              'caption_chunks': ['في حرارة يوليو ١١٨٧ م:', 'وقع أعظم كمين عسكري', 'في تاريخ الحروب الصليبية!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة واسعة لتلال قرون حطين وبحيرة طبريا في الأفق (Establishing Aerial Shot)',
              'wikimedia_exact_files': ['File:Horns of Hattin 1.jpg', 'File:Battle of Hattin landscape.jpg'],
              'wikimedia_queries': ['Horns of Hattin', 'Sea of Galilee Tiberias landscape']},
             {'arabic_sentence': 'تحرك جيش الصليبيين بكامل دروعه الثقيلة في هضبة طبريا الجافة، وهم يتساقطون من '
                                 'العطش.',
              'caption_chunks': ['تحرك فرسان الصليبيين بدروعهم الثقيلة',
                                 'في صحراء طبريا الجافة',
                                 'وهم يتساقطون من شدة العطش!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة تاريخية لتحرك الجيوش بالدروع الثقيلة (Crusader Heavy Armor Shot)',
              'wikimedia_exact_files': ['File:Saladin and Guy of Lusignan after Battle of Hattin.jpg'],
              'wikimedia_queries': ['Battle of Hattin medieval manuscript', 'Crusaders medieval painting']},
             {'arabic_sentence': 'وصلاح الدين الأيوبي كان قد سيطر مسبقاً على كل ينابيع المياه ومنعهم من الوصول '
                                 'للبحيرة.',
              'caption_chunks': ['صلاح الدين الأيوبي',
                                 'سيطر مسبقاً على كل ينابيع المياه',
                                 'ومنعهم من الوصول للبحيرة!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة مخطوطة إسلامية أيوبية تظهر عبقرية التخطيط والقيادة (Manuscript Tactical Shot)',
              'wikimedia_exact_files': ['File:Saladin Rex Aegypti.jpg', 'File:Statue of Saladin in Damascus.jpg'],
              'wikimedia_queries': ['Saladin manuscript portrait', 'Statue of Saladin Damascus']},
             {'arabic_sentence': 'وعندما حاصرهم عند قرون حطين، أمر بإشعال النار في الأعشاب الشوكية الجافة في اتجاه '
                                 'الرياح!',
              'caption_chunks': ['وعند تلال حطين:',
                                 'أمر بإشعال النيران في الأعشاب الجافة',
                                 'في اتجاه الرياح نحو الصليبيين!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة نيران وأعشاب برية محترقة في السهول (Grass Fire Battlefield Shot)',
              'wikimedia_exact_files': ['File:Horns of Hattin from North.jpg'],
              'wikimedia_queries': ['Horns of Hattin landscape', 'Battle of Hattin hill']},
             {'arabic_sentence': 'الدخان والحرارة والعطش شلوا حركة أقوى فرسان أوروبا قبل أن تبدأ المواجهة الحاسمة.',
              'caption_chunks': ['الدخان والحرارة والعطش', 'شلوا حركة فرسان أوروبا', 'قبل بدء الاشتباك الحاسم!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة تاريخية لانهيار فرسان الصليبيين واستسلام قادتهم (Surrender Scene Shot)',
              'wikimedia_exact_files': ['File:Bataille de Hattin.jpg'],
              'wikimedia_queries': ['Bataille de Hattin painting', 'Battle of Hattin surrender']},
             {'arabic_sentence': 'وسقطت خيمة الملك الأحمر، وأُسر قادة الجيش الصليبي بالكامل في معركة واحدة!',
              'caption_chunks': ['سقطت خيمة الملك الصليبي', 'وأُسر كبار قادتهم بالكامل', 'في يوم واحد خالد!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة لمخطوطة عربية تصف سقوط خيمة الملك (Historical Arabic Chronicle Shot)',
              'wikimedia_exact_files': ['File:Guy de Lusignan and Saladin.jpg'],
              'wikimedia_queries': ['Guy de Lusignan Saladin', 'Battle of Hattin medieval']},
             {'arabic_sentence': 'وبعد أسابيع قليلة، فُتحت أبواب القدس الشريف وعادت للمسلمين بعد قرن كامل من '
                                 'الاحتلال.',
              'caption_chunks': ['وبعد أسابيع قليلة:', 'عادت القدس الشريف لأهلها', 'بعد قرن كامل من الاحتلال!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة للقدس الشريف والمسجد الأقصى وقبة الصخرة (Jerusalem Golden Horizon)',
              'wikimedia_exact_files': ['File:Dome of the Rock and Mount of Olives.jpg',
                                        'File:Al-Aqsa Mosque by David Roberts.jpg'],
              'wikimedia_queries': ['Dome of the Rock Jerusalem historical', 'Al-Aqsa Mosque historical']},
             {'arabic_sentence': 'وضرب صلاح الدين للعالم أعظم مثال في التسامح والعفو وحماية الكنائس والمدنيين.',
              'caption_chunks': ['وضرب صلاح الدين للعالم',
                                 'أعظم مثال في التسامح والعفو',
                                 'وحماية المدنيين والمقدسات!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لمحراب صلاح الدين الأيوبي التاريخي (Saladin Minbar Close-up)',
              'wikimedia_exact_files': ['File:Minbar of Saladin.jpg'],
              'wikimedia_queries': ['Minbar of Saladin Al Aqsa', 'Saladin wood carving']},
             {'arabic_sentence': 'انتصار حطين لم يكن مجرد معركة حربية، بل كان إعادة رسم لخريطة الشرق كله.',
              'caption_chunks': ['نصر حطين التاريخي:', 'لم يكن مجرد معركة عسكرية', 'بل إعادة كتابة لتاريخ الشرق!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة عملات ودنانير أيوبية مذهبة من عهد صلاح الدين (Ayyubid Gold Dinar Shot)',
              'wikimedia_exact_files': ['File:Dinar of Saladin.jpg'],
              'wikimedia_queries': ['Ayyubid dinar Saladin gold coin', 'Saladin coin British Museum']},
             {'arabic_sentence': 'كيف استطاعت خطة عسكرية ذكية واحدة أن تعيد القدس وتخلد اسم صلاح الدين في كتب '
                                 'التاريخ؟',
              'caption_chunks': ['كيف استطاعت خطة عسكرية ذكية',
                                 'أن تعيد القدس الشريف',
                                 'وتخلد اسم صلاح الدين للأبد؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية مهيبة لأسوار القدس التاريخية وقت الغروب (Majestic Sunset Walls Shot)',
              'wikimedia_exact_files': ['File:Old City of Jerusalem Walls.jpg',
                                        'File:Jerusalem Old City Walls Sunset.jpg'],
              'wikimedia_queries': ['Jerusalem Old City Walls historical', 'Jerusalem walls sunset']}],
  'title': 'معركة حطين (٥٨٣ هـ): عبقرية صلاح الدين التي استردت القدس! #مخطوطات_منسية #التاريخ_الإسلامي #shorts',
  'topic_id': 'hattin_saladin_v3'},
 {'historical_metadata': {'event_name': 'صناعة السيوف الدمشقية واكتشاف أنابيب الكربون النانوية فيها',
                          'historical_period': 'من القرن الثالث إلى الثاني عشر الهجري / العصر الذهبي الإسلامي',
                          'historiographical_notes': 'رسالة الفيلسوف الكندي في السيوف وأجناسها تعد أقدم تصنيف علمي '
                                                     'دقيق في تاريخ المعادن يصف سبائك الفولاذ الدمشقي وطرق سقايتها '
                                                     'بالماء والزيوت.',
                          'key_figures': ['الحدادون والصناع الدمشقيون (صناع السيوف الجوهر)',
                                          'العالم أبو يوسف الكندي (صاحب رسالة في السيوف وأجناسها 260 هـ)',
                                          'أبو الريحان البيروني (مؤلف كتاب الجماهر في معرفة الجواهر 440 هـ)'],
                          'primary_and_secondary_sources': ['يعقوب بن إسحاق الكندي (ت. 256 هـ): رسالة في أنواع '
                                                            'السيوف والحديد، تحقيق عبد الرحمن زكي، القاهرة.',
                                                            'أبو الريحان البيروني (ت. 440 هـ): الجماهر في معرفة '
                                                            'الجواهر، دار الآفاق الجديدة، بيروت.',
                                                            'Reibold et al. (2006): Carbon nanotubes in an ancient '
                                                            'Damascus sabre, Nature 444, 286.'],
                          'verified_facts': ['تميزت السيوف الدمشقية بنقوش الجوهر المتموجة (Damask pattern) وصلابة '
                                             'استثنائية مع مرونة فائقة لا تنكسر.',
                                             'أثبتت دراسة علمية منشورة في مجلة Nature عام 2006 بقيادة جامعة دريسدن '
                                             'الألمانية وجود أنابيب كربون نانوية (Carbon Nanotubes) وأسلاك كربيد '
                                             'الإسمنتيت في شفرات الفولاذ الدمشقي القديم.',
                                             'توقف سر صناعة هذا الفولاذ في القرن الثامن عشر الميلادي بعد نضوب خامات '
                                             'الحديد الهندي المستورد (الوتز/Wootz) وفقدان أسرار المعالجة الحرارية.'],
                          'visual_disclosure': 'المشاهد تعرض سيوفاً دمشقية ومخطوطات إسلامية لرسالة الكندي وصوراً '
                                               'مجهرية إلكترونية موثقة لشفرات الفولاذ من متاحف الفن الإسلامي ومجلة '
                                               'Nature.'},
  'legacy_id': 'damascus_steel',
  'scenes': [{'arabic_sentence': 'في العصور الوسطى، سيوف دمشق صنعت أسطورة عجز علماء العالم عن تفسيرها لقرون!',
              'caption_chunks': ['في العصور الوسطى:', 'سيوف دمشق صنعت معجزة علمية', 'عجز علماء العالم عن تفسيرها!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة مقربة جداً لتموجات الجوهر على شفرة سيف دمشقي أصلي (Macro Damask Steel Blade)',
              'wikimedia_exact_files': ['File:Damascus steel sword blade close-up.jpg',
                                        'File:Wootz pattern macro.jpg'],
              'wikimedia_queries': ['Damascus steel blade pattern macro', 'Wootz sword pattern close up']},
             {'arabic_sentence': 'السيف الدمشقي كان قادراً على شطر خوذة حديدية دون أن ينثني، ويقطع حريرة طايرة من '
                                 'شدة حدته!',
              'caption_chunks': ['السيف الدمشقي الأصلي:',
                                 'كان يقطع الخوذة الحديدية دون انثناء',
                                 'ويشطر شعرة حرير طائرة في الهواء!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة لمخطوطة رسالة الكندي في السيوف وصناعة المعادن (Kindi Arabic Manuscript)',
              'wikimedia_exact_files': ['File:Shamshir sword MET.jpg'],
              'wikimedia_queries': ['Damascus shamshir sword Metropolitan', 'Islamic sword blade Met Museum']},
             {'arabic_sentence': 'السر كان في سبيكة الفولاذ الجوهري التي ابتكرها صناع دمشق بخبرة كيميائية مذهلة.',
              'caption_chunks': ['السر العجيب كان في سبيكة الفولاذ',
                                 'التي طورها صناع دمشق',
                                 'بخبرة كيميائية وحرارية مذهلة!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة لورشة حدادة دمشقية تراثية وأفران الصهر (Damascus Blacksmith Forge Shot)',
              'wikimedia_exact_files': ['File:Damascus bazaar metallurgy.jpg'],
              'wikimedia_queries': ['Damascus traditional craft', 'Islamic metallurgy workshop historical']},
             {'arabic_sentence': 'وعندما فحص علماء جامعة دريسدن الشفرة بالمجاهر الإلكترونية، وجدوا المفاجأة الصادمة!',
              'caption_chunks': ['في القرن الحادي والعشرين:',
                                 'فحص علماء جامعة دريسدن الشفرة',
                                 'بأحدث المجاهر الإلكترونية!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة مجهر إلكتروني حديث يظهر أنابيب الكربون النانوية (High-Tech Electron Microscope '
                           'Shot)',
              'wikimedia_exact_files': ['File:Transmission electron microscope.jpg'],
              'wikimedia_queries': ['Transmission electron microscope lab', 'Nanotechnology electron microscope']},
             {'arabic_sentence': 'اكتشفوا وجود أنابيب كربون نانوية فائقة المتانة داخل الفولاذ قبل أن يسمع العالم '
                                 'بالنانو تكنولوجي بألف عام!',
              'caption_chunks': ['المفاجأة الصادمة:',
                                 'وجود أنابيب كربون نانوية فائقة القوة',
                                 'قبل ظهور النانو تكنولوجي بألف سنة!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة رسم تخطيطي نانوي لأنابيب الكربون (Carbon Nanotubes Diagram Shot)',
              'wikimedia_exact_files': ['File:Carbon nanotube single wall.png',
                                        'File:Carbon Nanotubes Structure.jpg'],
              'wikimedia_queries': ['Carbon nanotube structure diagram', 'Nanotechnology carbon tube']},
             {'arabic_sentence': 'المعالجة الحرارية الإسلامية كانت تضيف ألياف الخشب وأوراق النباتات أثناء الصهر '
                                 'لتكوين هذه الأنابيب النانوية.',
              'caption_chunks': ['المعالجة الحرارية الإسلامية:',
                                 'كانت تدمج مواد عضوية محددة',
                                 'أنتجت تلك الأنابيب النانوية الخارقة!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة سيف دمشقي محفوظ في خزانة قصر توبكابي أو متحف اللوفر (Museum Display Shot)',
              'wikimedia_exact_files': ['File:Ottoman kilij with Damascus blade.jpg'],
              'wikimedia_queries': ['Ottoman Damascus blade Topkapi', 'Damascus sword Louvre Islamic art']},
             {'arabic_sentence': 'ووثق الفيلسوف الكندي والبيروني درجات نقاء هذا الحديد وأسماء أنواعه بدقة متناهية.',
              'caption_chunks': ['وثق الكندي والبيروني:',
                                 'أنواع هذا الحديد وسبائكه بدقة',
                                 'في أقدم كتب علم المعادن!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة كتاب الجماهر للبيروني ورسائل الكندي الفلسفية (Islamic Science Books)',
              'wikimedia_exact_files': ['File:Al-Biruni manuscript page.jpg'],
              'wikimedia_queries': ['Al Biruni manuscript Islamic science', 'Kindi treatise on swords manuscript']},
             {'arabic_sentence': 'ومع مطلع القرن التاسع عشر، اندثر السر الكيميائي وأصبح تقليد الفولاذ الأصلي لغزاً '
                                 'محيراً.',
              'caption_chunks': ['ومع مطلع القرن التاسع عشر:',
                                 'اندثرت أسرار الصناعة الأصلية',
                                 'وأصبح تقليدها لغزاً يحير العلماء!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لمقبض السيف المذهب المرصع بالأحجار الكريمة (Gilded Sword Hilt Close-up)',
              'wikimedia_exact_files': ['File:Mughal sword hilt jade.jpg'],
              'wikimedia_queries': ['Islamic sword hilt gold inlay', 'Damascus sword hilt Metropolitan']},
             {'arabic_sentence': 'وحتى اليوم، تعجز التكنولوجيا الحديثة عن إعادة إنتاج نفس خصائص السيف الدمشقي القديم '
                                 'بالكامل.',
              'caption_chunks': ['وحتى يومنا هذا:',
                                 'تعجز المصانع الحديثة عن إنتاج شفرة',
                                 'تطابق تماماً خصائص السيف القديم!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة لمختبر معادن وتجارب حديثة تحاول استنساخ الشفرة (Modern Metallurgy Lab)',
              'wikimedia_exact_files': ['File:Wootz steel ingot.jpg'],
              'wikimedia_queries': ['Wootz steel cake ingot', 'Metallurgy laboratory research']},
             {'arabic_sentence': 'كيف سبق علماء وحرفيو دمشق أرقى مختبرات القرن الحادي والعشرين بألف عام كاملة؟',
              'caption_chunks': ['كيف سبق صناع دمشق', 'مختبرات القرن الحادي والعشرين', 'بألف سنة كاملة؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية فنية للسيف الدمشقي بانعكاس الضوء على تموجات الجوهر (Artistic Glow Shot)',
              'wikimedia_exact_files': ['File:Damascus steel sword blade close-up.jpg'],
              'wikimedia_queries': ['Damascus steel blade pattern macro', 'Historic Damascus sword blade']}],
  'title': 'لغز الفولاذ الدمشقي: أقدم نانو تكنولوجي في التاريخ الإسلامي! #مخطوطات_منسية #التاريخ_الإسلامي #shorts',
  'topic_id': 'damascus_steel_nanotech_v3'},
 {'historical_metadata': {'event_name': 'فتح القسطنطينية ونقل الأسطول العثماني براً إلى مضيق القرن الذهبي',
                          'historical_period': '20 جمادى الأولى 857 هـ / 29 مايو 1453 م (عهد السلطان محمد الفاتح)',
                          'historiographical_notes': 'توثق المصادر العثمانية والبيزنطية المعاصرة للفتح (مثل تاريخ '
                                                     'طورسون بك ومذكرات كريتوفولوس) الانبهار بالخطة الهندسية لنقل '
                                                     'السفن برياً عبر خليج البوسفور إلى القرن الذهبي.',
                          'key_figures': ['السلطان محمد الفاتح (سلطان الدولة العثمانية، 21 عاماً)',
                                          'الإمبراطور البيزنطي قسطنطين الحادي عشر',
                                          'المهندس أوربان المجري (صانع مدفع الدردنيل الضخم)',
                                          'الشيخ آق شمس الدين (معلم الفاتح ومرشده الروحي)'],
                          'primary_and_secondary_sources': ['طورسون بك (ت. 896 هـ): تاريخ أبي الفتح، تحقيق وتقديم د. '
                                                            'أحمد عبد الرحيم مصطفى، القاهرة.',
                                                            'ابن إياس (ت. 930 هـ): بدائع الزهور في وقائع الدهور، '
                                                            'الهيئة المصرية للكتاب، ج2.',
                                                            'Critobulus of Imbros: History of Mehmed the Conqueror, '
                                                            'translated by Charles T. Riggs, Princeton University '
                                                            'Press.'],
                          'verified_facts': ['ظلت أسوار القسطنطينية منيعة لأكثر من 1000 عام واستعصت على أكثر من 20 '
                                             'حصاراً عسكرياً عبر التاريخ.',
                                             'أغلق البيزنطيون مضيق القرن الذهبي بسلسلة حديدية عملاقة منعت الأسطول '
                                             'العثماني من دخول الخليج.',
                                             'أمر السلطان محمد الفاتح بنقل أكثر من 70 سفينة حربية فوق قمم تلال غلاطة '
                                             'بعد دهن الألواح الخشبية بالزيوت والشحوم في ليلة واحدة مباغتة.',
                                             'صنع المهندس أوربان مدفعاً برونزياً عملاقاً يزن أكثر من 17 طناً يطلق '
                                             'قذائف حجرية تزن 600 كجم لدك الأسوار الثيودوسية.'],
                          'visual_disclosure': 'المشاهد تعرض لوحات تاريخية ومدافع برونزية أصلية وصوراً فوتوغرافية '
                                               'لأسوار القسطنطينية العظيمة ومضيق القرن الذهبي من المتاحف العالمية '
                                               'تحت رخص الملكية العامة والمشاع الإبداعي.'},
  'legacy_id': 'constantinople_conquest',
  'scenes': [{'arabic_sentence': 'لأكثر من ألف عام، وقفت أسوار القسطنطينية كأمنع حصن عسكري استعصى على كل جيوش '
                                 'التاريخ!',
              'caption_chunks': ['لأكثر من ألف سنة:',
                                 'وقفت أسوار القسطنطينية كأمنع حصن',
                                 'استعصى على كل جيوش التاريخ!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة واسعة لأسوار القسطنطينية الثيودوسية الشاهقة (Theodosian Walls Establishing Shot)',
              'wikimedia_exact_files': ['File:Walls of Constantinople 01.jpg', 'File:Theodosian Walls Istanbul.jpg'],
              'wikimedia_queries': ['Walls of Constantinople historical', 'Theodosian Walls Istanbul']},
             {'arabic_sentence': 'وسلسلة حديدية ضخمة كانت تغلق مضيق القرن الذهبي بالكامل أمام أي سفينة حربية تقترب.',
              'caption_chunks': ['سلسلة حديدية عملاقة', 'كانت تغلق مضيق القرن الذهبي', 'أمام كل سفن العالم!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة للسلسلة الحديدية العملاقة التي أغلقت القرن الذهبي (Great Iron Chain Shot)',
              'wikimedia_exact_files': ['File:Golden Horn Chain Military Museum Istanbul.jpg'],
              'wikimedia_queries': ['Golden Horn chain Istanbul military museum', 'Chain of the Golden Horn']},
             {'arabic_sentence': 'لكن في سنة ألف وأربعمئة وثلاثة وخمسين، السلطان محمد الفاتح بعمر واحد وعشرين عاماً '
                                 'نفذ المستحيل!',
              'caption_chunks': ['في سنة ١٤٥٣ م:', 'السلطان محمد الفاتح بعمر ٢١ سنة', 'نفذ فكرة عجزت عنها العقول!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة رسم تاريخي للسلطان الشاب محمد الفاتح (Mehmed the Conqueror Portrait)',
              'wikimedia_exact_files': ['File:Gentile Bellini - Sultan Mehmed II.jpg'],
              'wikimedia_queries': ['Sultan Mehmed II Gentile Bellini', 'Mehmed the Conqueror portrait']},
             {'arabic_sentence': 'دهن آلاف الألواح الخشبية بالزيوت والشحوم، ونقل سبعين سفينة حربية فوق قمم الجبال في '
                                 'ليلة واحدة!',
              'caption_chunks': ['دهن الألواح الخشبية بالزيوت',
                                 'ونقل سبعين سفينة حربية فوق الجبال',
                                 'في ليلة واحدة مذهلة!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة لألواح خشبية مدهونة بالزيوت وسفن تُسحب فوق التلال (Ships Over Hills Painting)',
              'wikimedia_exact_files': ['File:Zonaro Mehmed II ships.jpg'],
              'wikimedia_queries': ['Zonaro Ottoman fleet ships Golden horn', 'Mehmed II transport ships overland']},
             {'arabic_sentence': 'واستيقظ المدافعون عن المدينة مذهولين ليجدوا الأسطول العثماني داخل مياه القرن '
                                 'الذهبي خلف السلسلة!',
              'caption_chunks': ['استيقظ المدافعون في الفجر',
                                 'ليجدوا الأسطول العثماني داخل الخليج',
                                 'خلف السلسلة الحديدية تماماً!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة لمياه القرن الذهبي وقت الفجر والسفن العثمانية تنزل فيها (Dawn Fleet Golden Horn)',
              'wikimedia_exact_files': ['File:Golden Horn Istanbul sunrise.jpg'],
              'wikimedia_queries': ['Golden Horn Istanbul sunrise', 'Golden Horn historical painting']},
             {'arabic_sentence': 'مع أضخم مدفع برونزي في التاريخ صنعه المهندس أوربان، يطلق قذائف حجرية تزن ستمئة '
                                 'كيلوجرام!',
              'caption_chunks': ['مع أضخم مدفع برونزي في التاريخ', 'صنعه المهندس أوربان', 'بقذائف تزن ٦٠٠ كيلوجرام!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة للمدفع العثماني البرونزي العملاق مدفع أوربان (Dardanelles Great Gun Shot)',
              'wikimedia_exact_files': ['File:Dardanelles Gun.jpg'],
              'wikimedia_queries': ['Dardanelles Gun Fort Nelson', 'Basilic cannon Mehmed']},
             {'arabic_sentence': 'دكت المدافع العملاقة أقوى أسوار العالم وحطمت أسطورة الحصن الذي لا يقهر.',
              'caption_chunks': ['دكت المدافع أقوى أسوار العالم', 'وحطمت أسطورة الحصن', 'الذي لا يُقهر عبر العصور!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة دك الأسوار البيزنطية وانهيار الحصون القديمة (Bombardment of Walls Painting)',
              'wikimedia_exact_files': ['File:Siege of Constantinople 1453 painting.jpg'],
              'wikimedia_queries': ['Siege of Constantinople 1453 painting', 'Fall of Constantinople Zonaro']},
             {'arabic_sentence': 'وفي التاسع والعشرين من مايو، فُتحت المدينة ودخل السلطان الشاب ليمنح الأمان لجميع '
                                 'سكانها.',
              'caption_chunks': ['في ٢٩ مايو ١٤٥٣ م:', 'فُتحت المدينة الخالدة', 'ومنح السلطان الأمان لجميع السكان!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لمحمد الفاتح يدخل القسطنطينية ويؤمن الكنائس والأهالي (Entry into Constantinople)',
              'wikimedia_exact_files': ['File:The Entry of Sultan Mehmed II into Constantinople.jpg'],
              'wikimedia_queries': ['Entry of Sultan Mehmed II into Constantinople', 'Mehmed II Hagia Sophia entry']},
             {'arabic_sentence': 'فتح القسطنطينية أنهى العصور الوسطى رسمياً وبدأ عصراً جديداً غير خريطة الكوكب.',
              'caption_chunks': ['فتح القسطنطينية:',
                                 'أنهى العصور الوسطى رسمياً',
                                 'وبدأ عصراً جديداً غيّر خريطة العالم!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة معمارية مهيبة لآيا صوفيا ومآذنها التاريخية (Hagia Sophia Architectural Shot)',
              'wikimedia_exact_files': ['File:Hagia Sophia Mars 2013.jpg'],
              'wikimedia_queries': ['Hagia Sophia Istanbul historical', 'Hagia Sophia architecture']},
             {'arabic_sentence': 'كيف غيرت شجاعة شاب في مقتبل العمر وفكرة هندسية مستحيلة مسار التاريخ البشري للأبد؟',
              'caption_chunks': ['كيف غيرت فكرة هندسية مستحيلة', 'وشجاعة قائد شاب', 'مسار التاريخ البشري للأبد؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية بانورامية لمضيق البوسفور وإسطنبول وقت الغروب (Bosphorus Sunset Horizon)',
              'wikimedia_exact_files': ['File:Bosphorus Istanbul Sunset.jpg'],
              'wikimedia_queries': ['Bosphorus Istanbul sunset silhouette', 'Istanbul skyline historic sunset']}],
  'title': 'فتح القسطنطينية (٨٥٧ هـ): لغز نقل السفن فوق الجبال ومدافع أوربان الخارقة! #مخطوطات_منسية '
           '#التاريخ_الإسلامي #shorts',
  'topic_id': 'constantinople_conquest_v3'},
 {'historical_metadata': {'event_name': 'ابتكارات الزهراوي الطبية والجراحية في كتاب التصريف لمن عجز عن التأليف',
                          'historical_period': 'القرن الرابع الهجري / العاشر الميلادي (عهد الخلافة الأموية بالأندلس)',
                          'historiographical_notes': 'المقالة الثلاثون من كتاب التصريف تعتبر أقدم أطلس مصور للأدوات '
                                                     'الجراحية في تاريخ الطب الإنساني.',
                          'key_figures': ['أبو القاسم خلف بن عباس الزهراوي (ت. 404 هـ / 1013 م)'],
                          'primary_and_secondary_sources': ['أبو القاسم الزهراوي: كتاب التصريف لمن عجز عن التأليف '
                                                            '(المقالة 30 في الجراحة).',
                                                            'ابن أبي أصيبعة: عيون الأنباء في طبقات الأطباء، دار '
                                                            'الثقافة، بيروت.'],
                          'verified_facts': ['ابتكر الزهراوي أكثر من مائتي أداة جراحية صنعت من الفولاذ والفضة ورسمها '
                                             'بدقة في كتابه الخالد.',
                                             'أول من استخدم خيوط أمعاء الحيوانات (Catgut) في خياطة الجروح الداخلية '
                                             'والتي لا تزال مستخدمة عالمياً.',
                                             'ترجم جيرارد الكريموني كتابه إلى اللاتينية وظل المرجع الأساسي لكليات '
                                             'الطب في جامعات أوروبا لخمسة قرون.'],
                          'visual_disclosure': 'المشاهد تعرض مخطوطات أصلية لكتاب التصريف ورسومات الأدوات الجراحية '
                                               'ومعالم قرطبة التاريخية من ويكيميديا كومنز برخص الملكية العامة.'},
  'legacy_id': 'zahrawi_medicine',
  'scenes': [{'arabic_sentence': 'في قرطبة القرن العاشر، انطلقت أعظم ثورة جراحية في تاريخ الطب!',
              'caption_chunks': ['في قرطبة القرن العاشر:', 'انطلقت أعظم ثورة جراحية', 'في تاريخ الطب!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة واسعة لأروقة مدينة الزهراء وجامع قرطبة (Cordoba Heritage Shot)',
              'wikimedia_exact_files': ['File:Medina Azahara 010.jpg',
                                        'File:Madinat al-Zahra (50014910213) (cropped).jpg'],
              'wikimedia_queries': ['Medina Azahara Cordoba ruins',
                                    'Madinat al-Zahra archaeological site',
                                    'Medina Azahara']},
             {'arabic_sentence': 'الطبيب العبقري أبو القاسم الزهراوي ابتكر أدوات جراحية لم يعرفها العالم.',
              'caption_chunks': ['الطبيب العبقري الزهراوي', 'ابتكر أدوات جراحية دقيقة', 'لم يعرفها العالم من قبل!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة لمخطوطة كتاب التصريف مع رسومات الأدوات الجراحية (Zahrawi Surgical Manuscript)',
              'wikimedia_exact_files': ['File:The Chirurgerie of Albucasis, 15th C Wellcome M0007157.jpg',
                                        'File:Treatise on Surgery of al-Zahrawi (CBL Ar 3172, ff. 49b-50a).jpg'],
              'wikimedia_queries': ['Al-Zahrawi surgical instruments manuscript', 'Surgical tools Albucasis']},
             {'arabic_sentence': 'صمم أكثر من مئتي أداة: من المشارط والملاقط إلى مناشير العظام الدقيقة!',
              'caption_chunks': ['صمم أكثر من مائتي أداة:',
                                 'من المشارط والملاقط والمناشير',
                                 'المصنوعة من الفولاذ النقي!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة مقربة لأدوات جراحية فولاذية إسلامية في متحف (Historical Forceps Shot)',
              'wikimedia_exact_files': ['File:Albucasis, Chirurgia Albucasum; Cauteries various. Wellcome '
                                        'M0006553.jpg'],
              'wikimedia_queries': ['Islamic surgical tools museum', 'Historic forceps surgical instrument']},
             {'arabic_sentence': 'وابتكر خيوط الجراحة القابلة للذوبان من أمعاء الحيوانات، وهي مستخدمة حتى اليوم!',
              'caption_chunks': ['وابتكر خيوط الجراحة',
                                 'القابلة للذوبان من أمعاء الحيوانات',
                                 'وهي مستخدمة حتى اليوم!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة مخطوطة تصف خيوط الجراحة الداخلية (Catgut Surgical Suture)',
              'wikimedia_exact_files': ['File:Albucasis, Chirurgia Albucasum. Wellcome M0004100.jpg',
                                        'File:Albucasis, Chirurgia Albucasum. Wellcome M0004101.jpg'],
              'wikimedia_queries': ['Historical suture medical manuscript', 'Zahrawi catgut suture']},
             {'arabic_sentence': 'ووثق كل عملية بالرسم في موسوعته الكبرى: كتاب التصريف.',
              'caption_chunks': ['وثق كل خطوة جراحية بالرسم',
                                 'في موسوعته الكبرى:',
                                 'كتاب التصريف لمن عجز عن التأليف!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة لأطباء في غرفة عمليات أندلسية تاريخية (Andalusian Hospital Scene)',
              'wikimedia_exact_files': ['File:Albucasis blistering a patient in the hospital at Cordova. Wellcome '
                                        'L0015000.jpg'],
              'wikimedia_queries': ['Kitab al Tasrif manuscript', 'Al Zahrawi book page']},
             {'arabic_sentence': 'وتُرجم كتابه إلى اللاتينية، وظل مرجع الجراحة الأول في أوروبا خمسة قرون!',
              'caption_chunks': ['تُرجم كتابه إلى اللاتينية',
                                 'وظل مرجع الجراحة الأول في أوروبا',
                                 'لخمسة قرون كاملة!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة لجامعة ساليرنو ومونبلييه في أوروبا (Medieval European University)',
              'wikimedia_exact_files': ['File:Albucasis, Chirurgia Albucasum, 14th C Wellcome M0004106.jpg'],
              'wikimedia_queries': ['Medieval university medicine Latin manuscript', 'Salerno medical school']},
             {'arabic_sentence': 'حتى اليوم، تحمل أدوات غرف العمليات في العالم تصميم الزهراوي نفسه.',
              'caption_chunks': ['حتى هذه اللحظة:', 'معظم أدوات غرف العمليات', 'تحمل تصميم الزهراوي نفسه!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة لغرفة عمليات حديثة وأدوات الجراحة المعاصرة (Modern Operating Room)',
              'wikimedia_exact_files': ['File:Instruments-chirurgicaux-19e-p1030424.jpg'],
              'wikimedia_queries': ['Modern surgical forceps scalpel', 'Surgical instruments steel tray']},
             {'arabic_sentence': 'لذلك لُقب في الغرب بأبي الجراحة الحديثة، وخُلد اسمه في أشهر الأكاديميات.',
              'caption_chunks': ['لُقب في الغرب بأبي الجراحة', 'وخُلد اسمه في كبرى', 'المعاهد الطبية العالمية!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لمجسم تمثال الزهراوي ومخطوطاته (Zahrawi Commemorative Memorial)',
              'wikimedia_exact_files': ['File:Albucasis, Chirurgia Albucasum; title page. Wellcome M0004097.jpg'],
              'wikimedia_queries': ['Statue of Al-Zahrawi Cordoba', 'Albucasis portrait']},
             {'arabic_sentence': 'علماء الحضارة الإسلامية لم ينقلوا العلوم فقط، بل أسسوا الطب التجريبي.',
              'caption_chunks': ['علماء الحضارة الإسلامية:',
                                 'لم ينقلوا العلوم القديمة فقط',
                                 'بل أسسوا الطب التجريبي الحديث!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة أثرية لمنزل الزهراوي في مدينة الزهراء (Ruins of Madinat al-Zahra)',
              'wikimedia_exact_files': ['File:Portico - Madinat al-Zahra (3).JPG'],
              'wikimedia_queries': ['Medina Azahara archaeological site', 'Cordoba Andalus architecture']},
             {'arabic_sentence': 'كيف أنقذ عقل واحد في قرطبة ملايين الأرواح في غرف العمليات حتى اليوم؟',
              'caption_chunks': ['كيف استطاع عقل في قرطبة', 'أن ينقذ ملايين المرضى', 'في غرف العمليات حتى اليوم؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية فنية لمخطوطة الزهراوي مع انعكاس ضوء دافئ (Golden Manuscript Close-up)',
              'wikimedia_exact_files': ['File:Arabic-Pharmacological-manuscript-Iraq-13th.jpg'],
              'wikimedia_queries': ['Islamic medical manuscript illumination',
                                    'Arabic manuscript gold calligraphy']}],
  'title': 'أبو القاسم الزهراوي: جراح الأندلس الذي صمم أدوات غرف العمليات الحديثة! #مخطوطات_منسية #shorts',
  'topic_id': 'al_andalus_golden_medicine_zahrawi'},
 {'historical_metadata': {'event_name': 'ابتكارات الجزري الميكانيكية والهيدروليكية في ديار بكر',
                          'historical_period': 'أواخر القرن السادس الهجري / أوائل القرن السابع الهجري (عهد الدولة '
                                               'الأرتقية)',
                          'historiographical_notes': 'كتاب الجزري يعد ذروة الهندسة الميكانيكية في العصور الوسطى، '
                                                     'ويصفه مؤرخ التكنولوجيا دونالد هيل بأنه يسبق رسومات ليوناردو '
                                                     'دافنشي بقرنين كاملين.',
                          'key_figures': ['بديع الزمان أبو العز بن إسماعيل الجزري (ت. 602 هـ / 1206 م)'],
                          'primary_and_secondary_sources': ['الجزري: الجامع بين العلم والعمل النافع في صناعة الحيل، '
                                                            'تحقيق أحمد يوسف الحسن، حلب.',
                                                            'Donald R. Hill: The Book of Knowledge of Ingenious '
                                                            'Mechanical Devices, Reidel Publishing.'],
                          'verified_facts': ['اخترع الجزري عمود الكرنك (Crankshaft) الذي يحول الحركة الدائرية إلى '
                                             'ترددية، وهو أساس محركات السيارات والقطارات الحديثة.',
                                             'صنع ساعات مائية ميكانيكية ذاتية التشغيل وروبوتات متحركة تقدم المشروبات '
                                             'وتعزف الموسيقى.',
                                             'وثق آلاته برسومات هندسية ملونة ومفصلة في كتابه الجامع بين العلم والعمل '
                                             'النافع في صناعة الحيل.'],
                          'visual_disclosure': 'المشاهد تعرض صفحات أصلية ملونة من مخطوطات الجزري الهندسية ونماذج '
                                               'ساعات ميكانيكية أصلية من متاحف الفنون التكنولوجية العالمية تحت '
                                               'الملكية العامة.'},
  'legacy_id': 'jazari_robotics',
  'scenes': [{'arabic_sentence': 'قبل ثمانمئة عام، ابتكر مهندس مسلم أعظم الآلات الذاتية في التاريخ!',
              'caption_chunks': ['قبل ٨٠٠ عام:', 'ابتكر مهندس مسلم عبقري', 'أول آلات ذاتية في التاريخ!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة ملونة من مخطوطة الجزري لساعة الفيل الميكانيكية (Elephant Clock Manuscript)',
              'wikimedia_exact_files': ['File:"The Elephant Clock", Folio from a Book of the Knowledge of Ingenious '
                                        'Mechanical Devices by al-Jazari MET DP234075.jpg'],
              'wikimedia_queries': ['Al-Jazari Elephant Clock manuscript', 'Jazari automaton illustration']},
             {'arabic_sentence': 'بديع الزمان الجزري اخترع عمود الكرنك الذي يحول الحركة الدائرية لمستقيمة.',
              'caption_chunks': ['بديع الزمان الجزري', 'اخترع عمود الكرنك', 'الذي يحول الحركة الدائرية لمستقيمة!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة رسم هندسي لاختراع عمود الكرنك من مخطوطة الجزري (Crank Mechanism Drawing)',
              'wikimedia_exact_files': ['File:Ahmed III, MS 3472 folio Water raising machine.jpg'],
              'wikimedia_queries': ['Al-Jazari water-raising machine', 'Jazari piston pump mechanism']},
             {'arabic_sentence': 'هذا الابتكار هو أساس كل محرك سيارة وطائرة في عالمنا اليوم!',
              'caption_chunks': ['هذا الابتكار العبقري', 'هو الأساس الذي يعمل به', 'كل محرك سيارة وطائرة اليوم!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة لمحرك سيارة حديث يوضح حركة عمود الكرنك بالداخل (Modern Engine Crankshaft)',
              'wikimedia_exact_files': ['File:Machining crankshaft.jpg'],
              'wikimedia_queries': ['Car engine crankshaft mechanism', 'Internal combustion engine crankshaft']},
             {'arabic_sentence': 'وصنع أول فرقة موسيقية روبوتية: قارب يعزف الألحان دون لمس بشري!',
              'caption_chunks': ['صنع أول روبوت موسيقي مائي:', 'قارب ميكانيكي يعزف الألحان', 'بشكل ذاتي متكامل!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة لمخطوطة الجزري لروبوت عازف الموسيقى المائي (Musical Automaton Manuscript)',
              'wikimedia_exact_files': ['File:Al-Jazarī (d. 1206), The Musical Boat. Mamluk period, 1315.jpg'],
              'wikimedia_queries': ['Al-Jazari musical automaton manuscript', 'Jazari robot band page']},
             {'arabic_sentence': 'وصمم ساعة الفيل المائية: آلة هيدروليكية تحدد الوقت بدقة مذهلة!',
              'caption_chunks': ['صمم ساعة الفيل الخارقة:',
                                 'آلة هيدروليكية ذاتية الحركة',
                                 'تحدد الوقت بحركات ميكانيكية دقيقة!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة لنموذج ساعة الفيل ثلاثي الأبعاد في متحف التكنولوجيا (Reconstructed Elephant Clock)',
              'wikimedia_exact_files': ['File:Elephant clock, Dubai.jpg', 'File:1001 Inventions-5770568102.jpg'],
              'wikimedia_queries': ['Elephant clock replica Dubai museum', 'Jazari elephant clock working model']},
             {'arabic_sentence': 'ووثق أسرار آلاته في كتابه برسومات سبقت دافنشي بقرنين كاملين!',
              'caption_chunks': ['وثق كل تصاميمه في كتابه الخالد',
                                 'برسومات هندسية ملونة',
                                 'سبقت ليوناردو دافنشي بقرنين!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة لصفحة من كتاب الجامع بين العلم والعمل النافع (Jazari Book Page)',
              'wikimedia_exact_files': ['File:Al-Jazari - The Scribe Candle Clock.jpg'],
              'wikimedia_queries': ['Book of Knowledge of Ingenious Mechanical Devices',
                                    'Jazari mechanical manuscript page']},
             {'arabic_sentence': 'واخترع مضخات مياه مكبسية رفعت الأنهار إلى القلاع والمستشفيات.',
              'caption_chunks': ['اخترع مضخات المياه المزدوجة', 'التي رفعت مياه الأنهار', 'للقصور والمستشفيات!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة لمضخات المياه المزدوجة التي ترفع مياه الأنهار (Twin-Cylinder Pump)',
              'wikimedia_exact_files': ['File:Diyarbakır Thematic Exhibitions in Gendarmerie Building Water raising '
                                        'machine by Al-Jazari in 2024 6763.jpg',
                                        'File:Diyarbakır Thematic Exhibitions in Gendarmerie Building Water raising '
                                        'machine by Al-Jazari in 2024 6765.jpg'],
              'wikimedia_queries': ['Al-Jazari suction pump illustration', 'Jazari water pump drawing']},
             {'arabic_sentence': 'وحتى الأقفال المشفرة بالأرقام في الخزائن الحديثة، كان الجزري أول من صممها.',
              'caption_chunks': ['حتى الأقفال المشفرة بالأرقام',
                                 'المستخدمة في الخزائن الحديثة',
                                 'كان الجزري أول من اخترعها!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لأقفال ميكانيكية مشفرة بأرقام سرية (Combination Lock Manuscript)',
              'wikimedia_exact_files': ['File:ESS-32C082, Post-Medieval combination lock (FindID 286302).jpg'],
              'wikimedia_queries': ['Al-Jazari combination lock manuscript', 'Jazari safe lock drawing']},
             {'arabic_sentence': 'ويصفه مؤرخو العلوم في الغرب بأبي هندسة الروبوتات والتحكم الآلي.',
              'caption_chunks': ['يصفه علماء الغرب', 'بأنه الأب الروحي الحقيقي', 'لهندسة الروبوتات والتحكم الآلي!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة روبوتات صناعية متقدمة في مصنع حديث (Modern Industrial Robotics)',
              'wikimedia_exact_files': ['File:Robotic Arm Polishing Guitars at Martin Guitar Factory.jpg'],
              'wikimedia_queries': ['Industrial robot arm factory', 'Modern robotic automation system']},
             {'arabic_sentence': 'كيف وضع مهندس في القرن السادس الهجري شفرة الميكانيكا التي تحرك عالمنا؟',
              'caption_chunks': ['كيف استطاع مهندس عبقري',
                                 'أن يضع شفرة الميكانيكا',
                                 'التي تحرك عالمنا المعاصر اليوم؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية لرسم الجزري الهندسي مع حركة تروس ميكانيكية (Cogs and Gears Illustration)',
              'wikimedia_exact_files': ["File:Badi' al Zaman ibn al Razzaz al Jazari - Manuscript of Automata - "
                                        'Google Art Project.jpg'],
              'wikimedia_queries': ['Al-Jazari gears manuscript', 'Islamic mechanical engineering diagram']}],
  'title': 'بديع الزمان الجزري: مهندس عبقري اخترع عمود الكرنك وساعات الروبوت! #مخطوطات_منسية #shorts',
  'topic_id': 'al_jazari_mechanical_inventions'},
 {'historical_metadata': {'event_name': 'تأسيس علم الجبر وابتكار الخوارزميات في بيت الحكمة ببغداد',
                          'historical_period': 'القرن الثالث الهجري / التاسع الميلادي (عهد الخليفة العباسي المأمون)',
                          'historiographical_notes': 'كتاب الخوارزمي في الحساب الهندي وترجمته اللاتينية Algoritmi de '
                                                     'numero Indorum نشرت نظام العد الموضعي والصفر في أوروبا '
                                                     'والعالم.',
                          'key_figures': ['محمد بن موسى الخوارزمي (ت. 232 هـ / 847 م)'],
                          'primary_and_secondary_sources': ['الخوارزمي: كتاب المختصر في حساب الجبر والمقابلة، تحقيق '
                                                            'مشرفة وأحمد، القاهرة.',
                                                            'ابن النديم: الفهرست، دار المعرفة، بيروت.',
                                                            'Roshdi Rashed: Al-Khwarizmi: The Beginnings of Algebra, '
                                                            'Saqi Books.'],
                          'verified_facts': ['ألف كتاب المختصر في حساب الجبر والمقابلة، واشتق اسم الجبر (Algebra) في '
                                             'جميع لغات الأرض من عنوان كتابه.',
                                             'ابتكر مفهوم الخوارزميات (Algorithms) المشتق من اسمه مباشرة، وهو الكود '
                                             'الأساسي الذي تعمل به كل لغات البرمجة والذكاء الاصطناعي.',
                                             'أدخل نظام الصفر والأرقام العربية إلى العالم وحسب محيط الكرة الأرضية '
                                             'بدقة مذهلة بتكليف من المأمون.'],
                          'visual_disclosure': 'المشاهد تعرض صفحات أصلية من مخطوطات كتاب الجبر والمقابلة وشاشات '
                                               'برمجة حاسوبية حديثة ووثائق بيت الحكمة ببغداد تحت الملكية العامة.'},
  'legacy_id': 'khwarizmi_math',
  'scenes': [{'arabic_sentence': 'كل مرة تفتح هاتفك، تستخدم اختراعاً من بغداد قبل ألف ومئتي عام!',
              'caption_chunks': ['في كل مرة تستخدم فيها هاتفك:',
                                 'أنت تستخدم اختراعاً عبقرياً',
                                 'ابتكره عالم مسلم في بغداد!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة لمخطوطة كتاب الجبر والمقابلة للخوارزمي (Algebra Manuscript Page)',
              'wikimedia_exact_files': ['File:Possible depiction of al-Hariri, in the Maqamat of al-Hariri, 1237 CE, '
                                        'probably Baghdad.jpg'],
              'wikimedia_queries': ['Al-Khwarizmi algebra manuscript', 'Kitab al-Jabr wa-l-Muqabala page']},
             {'arabic_sentence': 'الخوارزمي، رئيس فلكيي بيت الحكمة، قرر حل أعقد معضلات الرياضيات.',
              'caption_chunks': ['محمد بن موسى الخوارزمي', 'رئيس علماء بيت الحكمة', 'قرر حل أعقد معضلات الرياضيات!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة لأروقة بيت الحكمة ببغداد وأعمدة الرخام (House of Wisdom Baghdad Shot)',
              'wikimedia_exact_files': ['File:Maqamat hariri.jpg'],
              'wikimedia_queries': ['House of wisdom Baghdad illustration', 'Scholars at House of Wisdom']},
             {'arabic_sentence': 'ألّف كتاب الجبر والمقابلة، ومنه اشتق العالم كلمة Algebra.',
              'caption_chunks': ['ألف كتاب الجبر والمقابلة:', 'ومنه اشتق العالم كلمة Algebra', 'في كل لغات الأرض!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة لكلمة الجبر مكتوبة بالخط الكوفي في مخطوطة قديمة (Al-Jabr Arabic Calligraphy)',
              'wikimedia_exact_files': ['File:Bodleian MS. Huntington 214 roll332 frame36.jpg'],
              'wikimedia_queries': ['Al-Khwarizmi book title manuscript', 'Algebra mathematical manuscript Arabic']},
             {'arabic_sentence': 'وأدخل الصفر ونظام الأرقام الموضعية الذي خلص البشرية من الأرقام الرومانية.',
              'caption_chunks': ['أدخل الصفر ونظام الترقيم', 'الذي أنقذ البشرية', 'من تعقيدات الأرقام الرومانية!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة لأرقام الصفر والأعداد الموضعية بالخط العربي (Zero and Arabic Numerals)',
              'wikimedia_exact_files': ['File:Evolution of Hindu-Arabic numerals.jpg'],
              'wikimedia_queries': ['Arabic numerals history manuscript', 'Concept of zero Arabic manuscript']},
             {'arabic_sentence': 'وابتكر الخطوات المنطقية المتسلسلة، فصار اسمه مصطلحاً عالمياً: الخوارزميات!',
              'caption_chunks': ['ابتكر الخطوات المنطقية', 'فتحول اسمه لمصطلح عالمي:', 'الخوارزميات (Algorithms)!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة كود برمجي متدفق على شاشة حاسوب متطورة (Binary Code and Algorithms)',
              'wikimedia_exact_files': ['File:Macro laptop coding (Unsplash).jpg',
                                        'File:Lines of code (Unsplash).jpg'],
              'wikimedia_queries': ['Algorithm flowchart diagram computer', 'Binary code computer science']},
             {'arabic_sentence': 'كل حاسوب وبرنامج وذكاء اصطناعي اليوم يعمل بخوارزمياته.',
              'caption_chunks': ['كل حاسوب وبرنامج وذكاء اصطناعي',
                                 'يعمل في عالمنا اليوم',
                                 'يعتمد كلياً على خوارزمياته!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة لرقاقات المعالجات الدقيقة والذكاء الاصطناعي (Microchip and AI Processor)',
              'wikimedia_exact_files': ['File:EPROM Microchip SuperMacro.jpg'],
              'wikimedia_queries': ['Microchip processor silicon wafer', 'Computer cpu silicon chip']},
             {'arabic_sentence': 'ووضع أدق الجداول الفلكية، وحسب محيط الأرض بدقة حيرت أوروبا.',
              'caption_chunks': ['وضع أدق الجداول الفلكية', 'وحسب محيط كوكب الأرض', 'بدقة حيرت علماء أوروبا!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة لمخطوطة فلكية وجداول حركة الكواكب للخوارزمي (Zij al-Sindhind Astronomical Table)',
              'wikimedia_exact_files': ['File:Tehran, Sipahsālār Mosque MS 682 fol. 24v-25r The Astronomical Tables '
                                        'for Sanjar.jpg'],
              'wikimedia_queries': ['Al-Khwarizmi astronomical tables Zij',
                                    'Astrolabe Islamic astronomy manuscript']},
             {'arabic_sentence': 'وأطلقت وكالات الفضاء اسمه على فوهة على القمر وكويكب في الفضاء.',
              'caption_chunks': ['تكريماً لفضله العظيم:', 'أُطلق اسمه على فوهة قمرية', 'وكويكب يسبح في الفضاء!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة طابع بريدي ونصب تذكاري للخوارزمي (Khwarizmi Memorial Statue)',
              'wikimedia_exact_files': ['File:Statue of Muhammad ibn Musa al-Khwarizmi in Urgench.jpg'],
              'wikimedia_queries': ['Statue of al-Khwarizmi Khiva', 'Khwarizmi monument Uzbekistan']},
             {'arabic_sentence': 'الحضارة الإسلامية لم تكن ماضياً، بل كانت العقل الذي بنى العالم الرقمي.',
              'caption_chunks': ['الحضارة الإسلامية:', 'لم تكن مجرد تاريخ مضى', 'بل العقل الذي بنى عصر التكنولوجيا!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة لمكتبة ومخطوطات بغداد العباسية الذهبية (Abbasid Baghdad Golden Age)',
              'wikimedia_exact_files': ['File:Maqamat al-Hariri, BNF Arabe 3924, first page. Dated 1188, by al-Qāsim '
                                        'ibn ʿAlī al- Ḥarīrī al-Baṣrī (1054-1122).jpg'],
              'wikimedia_queries': ['Maqamat of al-Hariri library Baghdad', 'Abbasid scholars manuscript']},
             {'arabic_sentence': 'كيف غيرت معادلات عقل في بغداد طريقة تفكير البشرية كلها؟',
              'caption_chunks': ['كيف غيرت معادلات عبقري في بغداد',
                                 'مسار العلوم البشرية',
                                 'وصنعت مستقبل التكنولوجيا؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية لكتاب الجبر مع رموز الرياضيات الحديثة والمعادلات (Algebra Symbols Close-up)',
              'wikimedia_exact_files': ['File:Formulas on an old blackboard (Unsplash).jpg'],
              'wikimedia_queries': ['Mathematical equations formulas blackboard', 'Algebra mathematics symbols']}],
  'title': 'محمد بن موسى الخوارزمي: مخترع الجبر ومؤسس ثورة البرمجة والحواسيب! #مخطوطات_منسية #shorts',
  'topic_id': 'al_khwarizmi_algebra_algorithms'},
 {'historical_metadata': {'event_name': 'صناعة خريطة العالم الفضية وكتاب نزهة المشتاق في صقلية',
                          'historical_period': 'منتصف القرن السادس الهجري / الثاني عشر الميلادي (548 هـ / 1154 م)',
                          'historiographical_notes': 'خريطة الإدريسي رسمت الجنوب في الأعلى والشمال في الأسفل وفق '
                                                     'التقاليد الجغرافية الإسلامية، وتعد قمة الإنجاز الخرائطي في '
                                                     'العصور الوسطى.',
                          'key_figures': ['الشريف الإدريسي السبتي (ت. 560 هـ / 1165 م)',
                                          'الملك روجر الثاني (ملك صقلية النورماندي)'],
                          'primary_and_secondary_sources': ['الشريف الإدريسي: نزهة المشتاق في اختراق الآفاق، دار '
                                                            'صادر، بيروت.',
                                                            'المقري التلمساني: نفح الطيب من غصن الأندلس الرطيب، '
                                                            'تحقيق إحسان عباس.'],
                          'verified_facts': ['نقش الإدريسي خريطة العالم الكروية على قرص دائري ضخم من الفضة الخالصة '
                                             'وزنه 400 رطل.',
                                             'أثبت كروية الأرض وقسم العالم لسبعة أقاليم مناخية دقيقة، ورسم منابع نهر '
                                             'النيل في بحيرات إفريقيا الاستوائية قبل أن يكتشفها الأوروبيون بسبعة '
                                             'قرون.',
                                             'ألف كتابه الجغرافي الخالد نزهة المشتاق في اختراق الآفاق الذي ظل أدق '
                                             'أطلس جغرافي للبشرية لأكثر من 300 عام.'],
                          'visual_disclosure': 'المشاهد تعرض الخريطة الأصلية الملونة للإدريسي من مخطوطة نزهة المشتاق '
                                               'وصور قصر النورمان في باليرمو وأدوات الملاحة البحرية تحت الملكية '
                                               'العامة.'},
  'legacy_id': 'idrisi_cartography',
  'scenes': [{'arabic_sentence': 'في عام ١١٥٤، أذهل جغرافي عربي العالم بأدق خريطة للأرض!',
              'caption_chunks': ['في سنة ١١٥٤ م:', 'أذهل جغرافي عربي العالم', 'بأدق خريطة لكروية الأرض!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة بانورامية لخريطة العالم الدائرية الملونة للإدريسي (Tabula Rogeriana Map)',
              'wikimedia_exact_files': ["File:Al-Idrisi's world map.JPG"],
              'wikimedia_queries': ['Tabula Rogeriana Al-Idrisi 1154 map', 'Al-Idrisi world map circular']},
             {'arabic_sentence': 'في بلاط صقلية، كلف الملك روجر الشريف الإدريسي بأطلس شامل للأرض.',
              'caption_chunks': ['في بلاط صقلية:', 'كلف الملك الشريف الإدريسي', 'برسم أطلس شامل لكل بقاع الأرض!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة لقصر روجر الثاني الملكي في باليرمو بصقلية (Palazzo dei Normanni Palermo)',
              'wikimedia_exact_files': ['File:Cappella Palatina-ceiling-ISL15015.jpg'],
              'wikimedia_queries': ['Palazzo dei Normanni Palermo architecture', 'Palatine Chapel Palermo ceiling']},
             {'arabic_sentence': 'وصنع قرصاً فضياً يزن مئتي كيلوجرام، ونقش عليه تضاريس العالم بدقة.',
              'caption_chunks': ['صنع قرصاً من الفضة النقية', 'يزن مائتي كيلوجرام', 'ونقش عليه تضاريس الأرض بدقة!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة لقرص الفضة الكروي الضخم المنقوش عليه العالم (Silver Planisphere Depiction)',
              'wikimedia_exact_files': ['File:Tabula Rogeriana 1929 copy by Konrad Miller.jpg'],
              'wikimedia_queries': ['Antique celestial globe silver brass', 'Islamic world map sphere']},
             {'arabic_sentence': 'ورسم منابع النيل في البحيرات الاستوائية قبل أوروبا بسبعمئة عام!',
              'caption_chunks': ['رسم منابع نهر النيل', 'قبل استكشاف أوروبا لها', 'بسبعة قرون كاملة!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة مقربة لمنابع نهر النيل والبحيرات الاستوائية في خريطة الإدريسي (Nile Sources Map '
                           'Detail)',
              'wikimedia_exact_files': ['File:Book of Roger MS. Greaves 42 49b.jpg'],
              'wikimedia_queries': ['Idrisi map Nile sources mountains of the moon',
                                    'Nile river historical map Idrisi']},
             {'arabic_sentence': 'وقسم الأرض إلى سبعة أقاليم، وكتب دليلاً لكل مدينة وطريق تجاري.',
              'caption_chunks': ['قسم كوكب الأرض لسبعة أقاليم',
                                 'وكتب دليلاً جغرافياً شاملاً',
                                 'لكل الطرق والمدن والموانئ!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة لصفحة من كتاب نزهة المشتاق مع رسم الأقاليم السبعة (Nuzhat al-Mushtaq Manuscript)',
              'wikimedia_exact_files': ['File:89v 90r نزهة المشتاق Arabe 2221 BNF.jpg'],
              'wikimedia_queries': ['Nuzhat al-Mushtaq manuscript Bodleian', 'Al Idrisi book page']},
             {'arabic_sentence': 'وظلت خرائطه المرجع الملاحي الأول لبحارة المتوسط ثلاثة قرون.',
              'caption_chunks': ['ظلت خرائطه المرجع الملاحي الأول',
                                 'لبحارة وتجار العالم',
                                 'لأكثر من ثلاثة قرون كاملة!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة بحارة ومستكشفين يفحصون خريطة الإدريسي على متن سفينة (Navigators with Map)',
              'wikimedia_exact_files': ['File:Mediterranean chart fourteenth century2.jpg'],
              'wikimedia_queries': ['Medieval portolan chart Mediterranean', 'Maritime navigation astrolabe map']},
             {'arabic_sentence': 'وأثبت كروية الأرض بحسابات فلكية دقيقة، سبقت عصرها بقرون.',
              'caption_chunks': ['أثبت كروية الأرض بحسابات فلكية',
                                 'مؤكداً أن اليابسة والبحار',
                                 'مستقرة في الفضاء بتوازن مذهل!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة لإسطرلاب نحاسي أندلسي وبوصلة بحرية (Astrolabe and Compass Shot)',
              'wikimedia_exact_files': ['File:Britannica Astrolabe - Persian Astrolabe c.1712.jpg'],
              'wikimedia_queries': ['Islamic brass astrolabe instrument', 'Antique navigation quadrant astrolabe']},
             {'arabic_sentence': 'ورسم سواحل أوروبا وإفريقيا حتى الصين بتفاصيل غير مسبوقة.',
              'caption_chunks': ['رسم سواحل أوروبا وإفريقيا', 'حتى حدود الصين شرقاً', 'بتفاصيل دقيقة غير مسبوقة!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة لمخطوطة الإدريسي تظهر أوروبا وإفريقيا وآسيا (Eurasia in Idrisi Map)',
              'wikimedia_exact_files': ['File:Tabula Rogeriana - Northern France and Belgium.jpg'],
              'wikimedia_queries': ['Al-Idrisi regional map Bodleian library', 'Tabula Rogeriana section Europe']},
             {'arabic_sentence': 'ويعد الإدريسي أعظم جغرافي وراسم خرائط في العصور الوسطى.',
              'caption_chunks': ['يعد الإدريسي في تاريخ العلوم',
                                 'أعظم جغرافي ورسام خرائط',
                                 'في العصور الوسطى بلا منازع!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة لمتحف صقلية ومجسم الخريطة التذكاري (Palermo Museum Exhibition)',
              'wikimedia_exact_files': ['File:Estatua de Al-Idrisi en Ceuta.jpg'],
              'wikimedia_queries': ['Muhammad al-Idrisi memorial plaque', 'Al Idrisi statue Ceuta']},
             {'arabic_sentence': 'كيف رسم جغرافي عربي خريطة تطابق صور الأقمار الصناعية اليوم؟',
              'caption_chunks': ['كيف استطاع عالم عربي قبل قرون',
                                 'أن يرسم تضاريس الكوكب',
                                 'بدقة تطابق صور الأقمار اليوم؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية لكوكب الأرض من الفضاء الخارجي بجانب خريطة الإدريسي (Earth from Space '
                           'Comparison)',
              'wikimedia_exact_files': ['File:The Earth seen from Apollo 17.jpg'],
              'wikimedia_queries': ['Earth from space Blue Marble Apollo', 'Planet earth space view']}],
  'title': 'خريطة الشريف الإدريسي: كيف رسم المسلمون أدق خريطة لكروية الأرض في صقلية؟ #مخطوطات_منسية #shorts',
  'topic_id': 'al_idrisi_world_map_tabula_rogeriana'},
 {'historical_metadata': {'event_name': 'تأسيس علم الضوء والمناظر وتجربة القمرة المظلمة بالقاهرة',
                          'historical_period': 'القرن الخامس الهجري / الحادي عشر الميلادي (عهد الحاكم بأمر الله '
                                               'الفاطمي بالقاهرة)',
                          'historiographical_notes': 'كتاب المناظر تُرجم إلى اللاتينية تحت اسم De Aspectibus وأثر '
                                                     'مباشرة على روجر بيكون وكبلر وإسحاق نيوتن في تأسيس الفيزياء '
                                                     'الحديثة.',
                          'key_figures': ['أبو علي الحسن بن الحسن بن الهيثم (ت. 430 هـ / 1040 م)'],
                          'primary_and_secondary_sources': ['ابن الهيثم: كتاب المناظر، تحقيق د. عبد الحميد صبرة، '
                                                            'الكويت.',
                                                            'القفطي: إخبار العلماء بأخبار الحكماء، دار الكتب '
                                                            'العلمية، بيروت.',
                                                            'A. I. Sabra: The Optics of Ibn al-Haytham, Warburg '
                                                            'Institute.'],
                          'verified_facts': ['دحض نظريات إقليدس وبطليموس وأثبت علمياً أن الرؤية تحدث بسبب دخول الضوء '
                                             'المنعكس من الأجسام إلى العين.',
                                             'اخترع الغرفة المظلمة ذات الثقب الصغير (القمرة / Camera Obscura)، ومن '
                                             'اسمها العربي اشتق اسم الكاميرا عالمياً.',
                                             'ألّف كتاب المناظر في سبع مقالات، ووضع أول منهج علمي تجريبي صارم يعتمد '
                                             'على الملاحظة والرياضيات والتجربة المعملية.'],
                          'visual_disclosure': 'المشاهد تعرض صفحات أصلية من مخطوطات كتاب المناظر ورسومات تشريح العين '
                                               'وتجارب انكسار الضوء وجامع الأزهر بالقاهرة برخص المشاع الإبداعي '
                                               'والملكية العامة.'},
  'legacy_id': 'ibn_haytham_optics',
  'scenes': [{'arabic_sentence': 'في غرفة مظلمة بالقاهرة، ولد الاختراع الذي صنع كل كاميرا في يدك!',
              'caption_chunks': ['في غرفة مظلمة بالقاهرة:', 'ولد الاختراع الذي صنع', 'كل كاميرا في يدك اليوم!'],
              'is_night_scene': False,
              'scene_num': 1,
              'shot_type': 'لقطة لحزمة ضوء شمسية تنفذ من ثقب صغير في غرفة مظلمة (Light Beam Camera Obscura)',
              'wikimedia_exact_files': ['File:Da vinci - camera obscura (from notebooks 71) 0071-q75-644x596.jpg'],
              'wikimedia_queries': ['Camera obscura principle ray light beam',
                                    'Pinhole camera light ray experiment']},
             {'arabic_sentence': 'الحسن بن الهيثم أحدث أكبر ثورة في الفيزياء، وحطم نظريات اليونان.',
              'caption_chunks': ['الحسن بن الهيثم',
                                 'أحدث أكبر ثورة في تاريخ الفيزياء',
                                 'وحطم نظريات فلاسفة اليونان!'],
              'is_night_scene': False,
              'scene_num': 2,
              'shot_type': 'لقطة لمخطوطة كتاب المناظر مع رسم تشريحي دقيق للعين (Ibn al-Haytham Eye Anatomy '
                           'Manuscript)',
              'wikimedia_exact_files': ['File:The muscles of the eye. Wellcome M0007719.jpg',
                                        'File:Schematic Eye. Wellcome M0008582.jpg'],
              'wikimedia_queries': ['Ibn al-Haytham eye anatomy manuscript', 'Kitab al-Manazir eye diagram']},
             {'arabic_sentence': 'وأثبت أن العين لا تصدر أشعة، بل الضوء ينعكس من الأجسام إليها.',
              'caption_chunks': ['أثبت علمياً وتجريبياً:',
                                 'أن العين لا تصدر أشعة',
                                 'بل الضوء ينعكس من الأجسام إليها!'],
              'is_night_scene': False,
              'scene_num': 3,
              'shot_type': 'لقطة رسم تخطيطي لانعكاس أشعة الضوء من الجسم إلى بؤبؤ العين (Optics Reflection Diagram)',
              'wikimedia_exact_files': ['File:Ibn Al-Haytham portrait.jpg'],
              'wikimedia_queries': ['Light reflection refraction optics diagram',
                                    'Optics reflection ray experiment']},
             {'arabic_sentence': 'وصنع الغرفة المظلمة، القُمْرَة، ورأى المشهد الخارجي مقلوباً على الجدار.',
              'caption_chunks': ['صنع الغرفة المظلمة: القُمرة',
                                 'فرأى المشهد الخارجي ينعكس مقلوباً',
                                 'على الجدار بدقة مذهلة!'],
              'is_night_scene': False,
              'scene_num': 4,
              'shot_type': 'لقطة للبيت المظلم (القمرة) وعرض الصورة مقلوبة على الجدار (Pinhole Inverted Image)',
              'wikimedia_exact_files': ['File:Camera obscura2.jpg'],
              'wikimedia_queries': ['Camera obscura box illustration historical', 'Camera obscura inverted image']},
             {'arabic_sentence': 'ومن كلمة القُمْرَة اشتق العالم اسم الكاميرا التي في كل هاتف.',
              'caption_chunks': ['ومن الكلمة العربية القُمرة:',
                                 'اشتق العالم اسم الكاميرا (Camera)',
                                 'المستخدمة في كل هواتف العالم!'],
              'is_night_scene': False,
              'scene_num': 5,
              'shot_type': 'لقطة عدسات زجاجية وانكسار الضوء في منشور زجاجي (Glass Prism Light Refraction)',
              'wikimedia_exact_files': ['File:DispersionPrisme.jpg'],
              'wikimedia_queries': ['Glass prism light refraction dispersion', 'Optical lenses physics experiment']},
             {'arabic_sentence': 'وألّف كتاب المناظر، وأسس المنهج العلمي القائم على التجربة والقياس.',
              'caption_chunks': ['ألف كتابه الخالد المناظر',
                                 'وأسس لأول مرة في التاريخ',
                                 'المنهج العلمي القائم على التجربة!'],
              'is_night_scene': False,
              'scene_num': 6,
              'shot_type': 'لقطة لمخطوطة كتاب المناظر في سبع مقالات (Kitab al-Manazir Arabic Manuscript)',
              'wikimedia_exact_files': ['File:Kitab al-Manazir, Abu Ali Al-Hasan, 1572 (24357882068).jpg',
                                        'File:Tanqih al-Manazir.JPG'],
              'wikimedia_queries': ['Kitab al-Manazir manuscript optics', 'Book of Optics Ibn al-Haytham']},
             {'arabic_sentence': 'وترجم كتابه إلى اللاتينية، فبنى عليه كبلر ونيوتن نظريات الضوء.',
              'caption_chunks': ['تُرجم كتابه إلى اللاتينية', 'وبنى عليه كبلر ونيوتن', 'كل نظريات البصريات الحديثة!'],
              'is_night_scene': False,
              'scene_num': 7,
              'shot_type': 'لقطة للترجمة اللاتينية لكتاب المناظر وعليها رسومات نيوتن وكبلر (Latin Translation De '
                           'Aspectibus)',
              'wikimedia_exact_files': ['File:Kamāl al-Dīn al-Fārisī - Primary and secondary rainbow construction, '
                                        'around 1300.jpg'],
              'wikimedia_queries': ['Opticae thesaurus Alhazeni Risner 1572',
                                    'Ibn al-Haytham Latin translation page']},
             {'arabic_sentence': 'وقوانينه في انكسار الضوء هي أساس الألياف الضوئية التي تنقل الإنترنت.',
              'caption_chunks': ['قوانينه في انكسار الضوء',
                                 'هي الأساس العلمي للألياف الضوئية',
                                 'التي تنقل الإنترنت اليوم!'],
              'is_night_scene': False,
              'scene_num': 8,
              'shot_type': 'لقطة عدسات كاميرات سينمائية وألياف ضوئية فائقة السرعة (Cinema Lens and Optical Fibers)',
              'wikimedia_exact_files': ['File:Optical fiber cable-06ASD.jpg',
                                        'File:Biconic Fiber Optic Connector.jpg'],
              'wikimedia_queries': ['Fiber optic cables light pulse', 'Cinema camera lens elements glass']},
             {'arabic_sentence': 'وأعلنت اليونسكو عام الضوء احتفاءً بألف عام على ابتكاراته البصرية.',
              'caption_chunks': ['أعلنت منظمة اليونسكو عام الضوء',
                                 'احتفاءً بمرور ألف عام',
                                 'على ابتكارات ابن الهيثم الخالدة!'],
              'is_night_scene': False,
              'scene_num': 9,
              'shot_type': 'لقطة لطابع يونسكو التذكاري للحسن بن الهيثم وعام الضوء الدولي (UNESCO Year of Light '
                           'Alhazen)',
              'wikimedia_exact_files': ['File:Cosmic Light poster (iyl poster).jpg', 'File:Alhazen (122459248).jpg'],
              'wikimedia_queries': ['Ibn al-Haytham Year of Light 2015 UNESCO', 'Alhazen commemorative stamp']},
             {'arabic_sentence': 'كيف منح عالم في القاهرة البشرية عيوناً رقمية ترى أدق تفاصيل الكون؟',
              'caption_chunks': ['كيف استطاع عالم في القاهرة',
                                 'أن يمنح البشرية عيوناً رقمية',
                                 'تصور كل تفاصيل الكون؟'],
              'is_night_scene': False,
              'scene_num': 10,
              'shot_type': 'لقطة ختامية فنية لعدسة كاميرا ينعكس بداخلها الضوء الذهبي (Golden Camera Aperture '
                           'Close-up)',
              'wikimedia_exact_files': ['File:Canon EF-M 32mm F1.4 STM lens-aperture blades PNr°0803.jpg'],
              'wikimedia_queries': ['Camera aperture blades golden reflection',
                                    'Macro camera lens reflection glass']}],
  'title': 'الحسن بن الهيثم: مؤسس علم البصريات ومبتكر مبدأ الكاميرا في القاهرة الفاطمية! #مخطوطات_منسية #shorts',
  'topic_id': 'ibn_al_haytham_optics_camera_obscura'},
 {'topic_id': 'istanbul_observatory_taqi_al_din',
  'title': 'مرصد إسطنبول: القبة التي هُدمت بعد ثلاث سنوات! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء مرصد تقي الدين في إسطنبول ثم هدمه (983-988 هـ / 1577-1580 م)',
                          'historical_period': 'القرن العاشر الهجري / السادس عشر الميلادي (عهد السلطان مراد الثالث)',
                          'historiographical_notes': 'بُني المرصد في منطقة طوبخانة بغلطة سنة 1577م، وأُمر بهدمه سنة '
                                                     '1580م. أسباب الهدم موضع نقاش بين المؤرخين: تُذكر فتوى دينية '
                                                     'وضغط سياسي ونتائج الحرب والطاعون، ولا إجماع على سبب واحد.',
                          'key_figures': ['تقي الدين محمد بن معروف (ت. 993 هـ / 1585 م)'],
                          'primary_and_secondary_sources': ['تقي الدين محمد بن معروف: سدرة منتهى الأفكار في ملكوت '
                                                            'الأفلاك (زيج فلكي، مخطوط).',
                                                            'تاريخ سعد الدين (تاج التواريخ): وقائع السنوات 983-988 '
                                                            'هـ.',
                                                            "Sevim Tekeli: Taqi al-Din's Istanbul Observatory (دراسة "
                                                            'حديثة في تاريخ المرصد).'],
                          'verified_facts': ['تقي الدين عالم رياضيات وفلكي ومهندس، وُلد في دمشق وانتقل إلى إسطنبول '
                                             'وصار كبير منجمي السلطان مراد الثالث.',
                                             'بُني المرصد سنة 1577م في طوبخانة بغلطة، وزُوّد بأدوات منها سدس عملاق '
                                             'وربع دائرة وساعات ميكانيكية.',
                                             'رصد تقي الدين المذنب الذي ظهر سنة 1577م وسجّل أرصاده في زيجه.',
                                             'أُمر بهدم المرصد سنة 1580م بعد نحو ثلاث سنوات من العمل.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً تاريخية من ويكيميديا كومنز: منمنمة المرصد '
                                               'العثماني سنة 1577، ورسم المذنب كما رُصد فوق إسطنبول، وأدوات فلكية '
                                               'عثمانية، ومدينة إسطنبول في القرن السادس عشر.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #إسطنبول #تاريخ_العلوم #وثائقي #shorts'},
  'scenes': [{'scene_num': 1,
              'arabic_sentence': 'إسطنبول، 1577: بُني مرصد فلكي لم يعمّر طويلاً.',
              'caption_chunks': ['إسطنبول، 1577:', 'بُني مرصد فلكي', 'لم يعمّر طويلاً.'],
              'shot_type': 'لقطة واسعة لمدينة إسطنبول في القرن السادس عشر (Ottoman City Panorama)',
              'wikimedia_exact_files': ['File:Istanbul in the 16th century - right.jpg'],
              'wikimedia_queries': ['Istanbul 16th century miniature panorama'],
              'is_night_scene': False},
             {'scene_num': 2,
              'arabic_sentence': 'أشرف عليه تقي الدين، عالم رياضيات ومهندس في بلاط مراد الثالث.',
              'caption_chunks': ['أشرف عليه تقي الدين:', 'عالم رياضيات ومهندس', 'في بلاط مراد الثالث.'],
              'shot_type': 'بورتريه تقي الدين من مخطوط عثماني (Portrait of Taqi al-Din)',
              'wikimedia_exact_files': ['File:Taqi al din.jpg'],
              'wikimedia_queries': ['Taqi al-Din portrait Ottoman astronomer'],
              'is_night_scene': False},
             {'scene_num': 3,
              'arabic_sentence': 'وُلد في دمشق، ودرس في مصر، ثم صار كبير منجمي الدولة.',
              'caption_chunks': ['وُلد في دمشق،', 'ودرس في مصر،', 'ثم صار كبير منجمي الدولة.'],
              'shot_type': 'صورة لآلة السدس الفلكية لتقي الدين في متحف طوپقاپي (Taqi al-Din Sextant)',
              'wikimedia_exact_files': ['File:Sextant TakiyüddinRasid TopkapiPalaceMuseum.jpg'],
              'wikimedia_queries': ['Taqi al-Din sextant Topkapi'],
              'is_night_scene': False},
             {'scene_num': 4,
              'arabic_sentence': 'بنى مرصده فوق تلال غلطة: سدس عملاق، وربع دائرة، وساعات دقيقة.',
              'caption_chunks': ['بنى مرصده فوق تلال غلطة:', 'سدس عملاق، وربع دائرة،', 'وساعات دقيقة.'],
              'shot_type': 'منمنمة المرصد العثماني سنة 1577 (Ottoman Observatory Miniature)',
              'wikimedia_exact_files': ['File:Istambul observatory in 1577.jpg'],
              'wikimedia_queries': ['Istanbul observatory 1577 miniature'],
              'is_night_scene': False},
             {'scene_num': 5,
              'arabic_sentence': 'هدف تصحيح الجداول الفلكية بقياسات جديدة، لا التنجيم وحده.',
              'caption_chunks': ['هدف تصحيح الجداول الفلكية', 'بقياسات جديدة،', 'لا التنجيم وحده.'],
              'shot_type': 'نموذج ربع الدائرة من مرصد إسطنبول (Quadrant Model)',
              'wikimedia_exact_files': ['File:Rubu tahtasi modeli-Istanbul Rasathanesi2.jpg'],
              'wikimedia_queries': ['quadrant Islamic astronomy instrument'],
              'is_night_scene': False},
             {'scene_num': 6,
              'arabic_sentence': 'وفي 1577 ظهر مذنّب، فرصده تقي الدين وسجّل مساره.',
              'caption_chunks': ['وفي 1577 ظهر مذنّب،', 'فرصده تقي الدين', 'وسجّل مساره.'],
              'shot_type': 'رسم المذنب فوق إسطنبول سنة 1577 (Comet over Istanbul, 1577)',
              'wikimedia_exact_files': ["File:1577'de İstanbul'dan izlenen kuyruklu yıldız ve istanbul planı.png"],
              'wikimedia_queries': ['comet 1577 Istanbul'],
              'is_night_scene': True},
             {'scene_num': 7,
              'arabic_sentence': 'ثم جاءت الهزيمة والطاعون، فاتُّهم المرصد بأن رصده جلب النحس.',
              'caption_chunks': ['ثم جاءت الهزيمة والطاعون،', 'فاتُّهم المرصد', 'بأن رصده جلب النحس.'],
              'shot_type': 'منمنمة مدينة إسطنبول العثمانية (Ottoman Istanbul View)',
              'wikimedia_exact_files': ['File:Istanbul in the 16th century - left.jpg'],
              'wikimedia_queries': ['Ottoman Istanbul 16th century view'],
              'is_night_scene': False},
             {'scene_num': 8,
              'arabic_sentence': 'وبفتوى شيخ الإسلام أُمر بهدمه سنة 1580، بعد ثلاث سنوات.',
              'caption_chunks': ['وبفتوى شيخ الإسلام', 'أُمر بهدمه سنة 1580،', 'بعد ثلاث سنوات.'],
              'shot_type': 'برج غلطة في المنطقة التي بُني فيها المرصد (Galata Tower)',
              'wikimedia_exact_files': ['File:Galata Tower January 2015.JPG'],
              'wikimedia_queries': ['Galata Tower Istanbul'],
              'is_night_scene': False},
             {'scene_num': 9,
              'arabic_sentence': 'ضاعت أدواته وتوقف الرصد، وأوروبا كانت تبني مراصدها الأولى.',
              'caption_chunks': ['ضاعت أدواته وتوقف الرصد،', 'وأوروبا كانت تبني', 'مراصدها الأولى.'],
              'shot_type': 'ربع دائرة عثماني محفوظ في متحف (Ottoman Astrolabic Quadrant)',
              'wikimedia_exact_files': ['File:Ottoman Turkish - Astrolabic quadrant - Whipple Wh.6586.jpg'],
              'wikimedia_queries': ['Ottoman astrolabic quadrant'],
              'is_night_scene': False},
             {'scene_num': 10,
              'arabic_sentence': 'لم يهدمه الجهل وحده، بل السياسة والخوف.',
              'caption_chunks': ['لم يهدمه الجهل وحده،', 'بل السياسة والخوف.'],
              'shot_type': 'سقف برج غلطة المزخرف (Galata Tower Ceiling Detail)',
              'wikimedia_exact_files': ['File:Ceiling of Galata Tower.jpg'],
              'wikimedia_queries': ['Galata tower ceiling'],
              'is_night_scene': True}]},
 {'topic_id': 'harim_battle_1164',
  'title': 'معركة حارم 1164: ثلاثة أمراء في قفص واحد! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'معركة حارم بين نور الدين محمود زنكي والتحالف الصليبي (559 هـ / 1164 م)',
                          'historical_period': 'منتصف القرن السادس الهجري / الثاني عشر الميلادي (عهد نور الدين محمود '
                                               'زنكي)',
                          'historiographical_notes': 'وقعت المعركة قرب حارم شمال سوريا في صيف 1164م. تتفق المصادر '
                                                     'الإسلامية واللاتينية على أسر قادة التحالف، وتختلف في تفاصيل '
                                                     'أعداد القتلى؛ ويُنسب إلى نور الدين أنه أحسن معاملة الأسرى.',
                          'key_figures': ['نور الدين محمود بن عماد الدين زنكي (ت. 569 هـ / 1174 م)',
                                          'بوهمند الثالث أمير أنطاكية',
                                          'ريمون الثالث كونت طرابلس',
                                          'جوسلين الثالث كونت الرها'],
                          'primary_and_secondary_sources': ['ابن الأثير: الكامل في التاريخ، حوادث سنة 559 هـ.',
                                                            'ابن القلانسي: ذيل تاريخ دمشق، حوادث 559 هـ.',
                                                            'William of Tyre: Chronicon (المصدر اللاتيني المعاصر).'],
                          'verified_facts': ['جمع التحالف قوات أنطاكية وطرابلس والرها مع حاكم بيزنطي، وهُزم قرب حارم '
                                             'سنة 1164م.',
                                             'أُسر ثلاثة من كبار أمراء الشام الصليبي وأُرسلوا إلى حلب.',
                                             'سقطت حارم بعد المعركة، وأصبحت أنطاكية تحت ضغط نور الدين.',
                                             'ترك نور الدين أنطاكية ولم يحاصرها، وتوجّه إلى مصر.'],
                          'visual_disclosure': 'المشاهد تعرض قلعة الحصن وقلعة حلب وبوابة قلعة صلاح الدين بالقاهرة، '
                                               'ومنمنمة حصار من مخطوط أوروبي، وصورة الأمير ريمون الأنطاكي من مخطوط، '
                                               'ومسكوكات نور الدين محمود، وقلعة حلب وقلعة الحصن، وبوابة قلعة صلاح '
                                               'الدين بالقاهرة.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #نور_الدين_زنكي #معارك_إسلامية #وثائقي '
                                      '#shorts'},
  'scenes': [{'scene_num': 1,
              'arabic_sentence': 'صيف 1164: أنطاكية وطرابلس جمعتا جيشاً لوقف نور الدين.',
              'caption_chunks': ['صيف 1164:', 'أنطاكية وطرابلس', 'جمعتا جيشاً لوقف نور الدين.'],
              'shot_type': 'قلعة الحصن الصليبية قرب حمص (Krak des Chevaliers)',
              'wikimedia_exact_files': ['File:Krak des Chevaliers 01.jpg'],
              'wikimedia_queries': ['crusader states map 12th century'],
              'is_night_scene': False},
             {'scene_num': 2,
              'arabic_sentence': 'نور الدين محمود وحّد حلب ودمشق تحت رايته.',
              'caption_chunks': ['نور الدين محمود', 'وحّد حلب ودمشق', 'تحت رايته.'],
              'shot_type': 'مسكوكة نور الدين محمود من حلب (Nur al-Din Coin, Aleppo Mint)',
              'wikimedia_exact_files': ['File:Nur al-Din Mahmud ibn Zengi, Halab 1146-1174 CE.jpg'],
              'wikimedia_queries': ['Nur al-Din coin Aleppo'],
              'is_night_scene': False},
             {'scene_num': 3,
              'arabic_sentence': 'والتقيا قرب حارم شمال سوريا في معركة لم تستغرق يوماً.',
              'caption_chunks': ['والتقيا قرب حارم شمال سوريا', 'في معركة', 'لم تستغرق يوماً.'],
              'shot_type': 'منمنمة حصار من مخطوط أوروبي في القرن الثاني عشر (Medieval Siege Miniature)',
              'wikimedia_exact_files': ['File:Siege of Antioch, France, Lyon, Municipal Library, Ms 828 f. 033.jpg'],
              'wikimedia_queries': ['medieval siege miniature 12th century'],
              'is_night_scene': False},
             {'scene_num': 4,
              'arabic_sentence': 'انكسر التحالف، ووقع ثلاثة أمراء وكبير البيزنطيين في الأسر.',
              'caption_chunks': ['انكسر التحالف،', 'ووقع ثلاثة أمراء', 'وكبير البيزنطيين في الأسر.'],
              'shot_type': "الأمير ريمون الأنطاكي في مخطوط Historia d'Outremer (Raymond of Poitiers Miniature)",
              'wikimedia_exact_files': ['File:RaymondOfPoitiersWelcomingLouisVIIinAntioch.JPG'],
              'wikimedia_queries': ['Raymond of Poitiers miniature Antioch'],
              'is_night_scene': False},
             {'scene_num': 5,
              'arabic_sentence': 'بوهمند وريمون وجوسلين: ثلاثة حكام في قفص واحد.',
              'caption_chunks': ['بوهمند وريمون وجوسلين:', 'ثلاثة حكام', 'في قفص واحد.'],
              'shot_type': 'صورة نور الدين محمود زنكي من مصدر أوروبي (Portrait of Nur al-Din)',
              'wikimedia_exact_files': ['File:Nur ad-Din Zangi.jpg'],
              'wikimedia_queries': ['Nur ad-Din Zangi portrait'],
              'is_night_scene': False},
             {'scene_num': 6,
              'arabic_sentence': 'لم يذبحهم نور الدين، بل أحسن ضيافتهم وأرسلهم إلى حلب.',
              'caption_chunks': ['لم يذبحهم نور الدين،', 'بل أحسن ضيافتهم', 'وأرسلهم إلى حلب.'],
              'shot_type': 'البوابة الداخلية لقلعة حلب (Aleppo Citadel Inner Gate)',
              'wikimedia_exact_files': ['File:Aleppo Citadel 05 - Inner gate.jpg'],
              'wikimedia_queries': ['Aleppo citadel gate'],
              'is_night_scene': False},
             {'scene_num': 7,
              'arabic_sentence': 'وسقطت حارم، وصارت أنطاكية تدفع جزية وتطلب الأمان.',
              'caption_chunks': ['وسقطت حارم،', 'وصارت أنطاكية تدفع جزية', 'وتطلب الأمان.'],
              'shot_type': 'قلعة الحصن الصليبية قرب حمص (Krak des Chevaliers)',
              'wikimedia_exact_files': ['File:Krak des Chevaliers landscape (cropped).jpg'],
              'wikimedia_queries': ['Krak des Chevaliers crusader castle'],
              'is_night_scene': False},
             {'scene_num': 8,
              'arabic_sentence': 'كانت الصدمة أشد من الخسارة: أوروبا لم تتوقع سقوط أمرائها.',
              'caption_chunks': ['كانت الصدمة أشد من الخسارة:', 'أوروبا لم تتوقع', 'سقوط أمرائها.'],
              'shot_type': 'قلعة حلب من بعيد (Citadel of Aleppo)',
              'wikimedia_exact_files': ['File:Citadel of Aleppo.jpg'],
              'wikimedia_queries': ['Aleppo citadel view'],
              'is_night_scene': False},
             {'scene_num': 9,
              'arabic_sentence': 'ومع ذلك لم يمشِ نور الدين على أنطاكية، بل أسرع إلى مصر.',
              'caption_chunks': ['ومع ذلك لم يمشِ نور الدين', 'على أنطاكية،', 'بل أسرع إلى مصر.'],
              'shot_type': 'بوابة العزب بقلعة صلاح الدين في القاهرة (Bab al-Azab, Cairo Citadel)',
              'wikimedia_exact_files': ['File:Bab al-Azab, Gate to Selah-Al-Din (Saladin) Citadel, Cairo '
                                        '(9808278633).jpg'],
              'wikimedia_queries': ['Cairo citadel gate'],
              'is_night_scene': False},
             {'scene_num': 10,
              'arabic_sentence': 'النصر لا يكتمل إن لم تعرف متى تتوقف.',
              'caption_chunks': ['النصر لا يكتمل', 'إن لم تعرف', 'متى تتوقف.'],
              'shot_type': 'مسكوكة أخرى لنور الدين محمود من حلب (Nur al-Din Coin, Aleppo)',
              'wikimedia_exact_files': ['File:Nur al-Din Mahmud 1146-1173 CE (Aleppo mint).jpg'],
              'wikimedia_queries': ['Nur al-Din Mahmud coin'],
              'is_night_scene': False}]},
 {'topic_id': 'qarmatians_black_stone_930',
  'title': 'سرقة الحجر الأسود: يوم دخل القرامطة مكة! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'هجوم القرامطة على مكة واقتلاع الحجر الأسود (317-318 هـ / 930 م) ثم إعادته '
                                        'سنة 339 هـ / 951 م',
                          'historical_period': 'القرن الرابع الهجري / العاشر الميلادي (العصر العباسي الثاني)',
                          'historiographical_notes': 'تتفق المصادر الإسلامية على اقتياد القرامطة الحجر الأسود إلى '
                                                     'الأحساء وعلى إعادته بعد نحو اثنين وعشرين عاماً، وتختلف في '
                                                     'أعداد القتلى وفي تفاصيل المفاوضات التي سبقت الإعادة؛ ويذكر بعض '
                                                     'المؤرخين أن الحجر أُعيد مشظّى فجُمع في إطار من فضة.',
                          'key_figures': ['أبو طاهر سليمان الجنابي (قائد القرامطة)',
                                          'أبو سعيد الجنابي (مؤسس دولتهم)',
                                          'المقتدر بالله ثم المطيع لله (خلفاء بني العباس)'],
                          'primary_and_secondary_sources': ['ابن الأثير: الكامل في التاريخ، حوادث سنة 317 هـ.',
                                                            'ابن كثير: البداية والنهاية، حوادث سنة 317 هـ وسنة 339 '
                                                            'هـ.',
                                                            'المسعودي: مروج الذهب ومعادن الجوهر.',
                                                            "Farhad Daftary: The Isma'ilis: Their History and "
                                                            'Doctrines.'],
                          'verified_facts': ['قاد أبو طاهر الجنابي هجوماً على مكة في موسم الحج سنة 930 م، وقُتل عدد '
                                             'من الحجاج.',
                                             'نُقل الحجر الأسود إلى الأحساء في شرق الجزيرة العربية وبقي عند القرامطة '
                                             'نحو اثنين وعشرين عاماً.',
                                             'تعطّلت رحلات الحج إلى مكة في سنوات سيطرة القرامطة على الطرق.',
                                             'أُعيد الحجر الأسود إلى مكة سنة 951 م.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً تاريخية من ويكيميديا كومنز: رسم عثماني للكعبة، '
                                               'وخريطتين لدولة القرامطة، وصورة لمصلّين عند الحجر الأسود، وحصن تاروت، '
                                               'ونقشاً لخروج المحمل سنة 1861، ومسكوكة عباسية، وصفحة مخطوط عن الحج، '
                                               'وصورة تاريخية للكعبة حوالي 1880.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #القرامطة #مكة #وثائقي #shorts'},
  'scenes': [{'scene_num': 1,
              'arabic_sentence': 'مكة، 930: الحجاج يطوفون، وجيش قادم من الشرق لا يريد حجاً.',
              'caption_chunks': ['مكة، 930:', 'الحجاج يطوفون،', 'وجيش قادم من الشرق', 'لا يريد حجاً.'],
              'shot_type': 'لقطة واسعة للكعبة في رسم عثماني (Ottoman Depiction of the Kaaba)',
              'wikimedia_exact_files': ['File:Mohammed kaaba 1315 wide.jpg'],
              'wikimedia_queries': ['Kaaba Ottoman miniature 14th century'],
              'is_night_scene': False},
             {'scene_num': 2,
              'arabic_sentence': 'قاد أبو طاهر الجنابي قرامطة البحرين، خارجين على الخلافة العباسية.',
              'caption_chunks': ['قاد أبو طاهر الجنابي', 'قرامطة البحرين،', 'خارجين على الخلافة العباسية.'],
              'shot_type': 'خريطة بلاد القرامطة سنة 913 (Qarmatians 913 AD Map)',
              'wikimedia_exact_files': ['File:Qarmatians 913 AD.png'],
              'wikimedia_queries': ['Qarmatians map 10th century'],
              'is_night_scene': False},
             {'scene_num': 3,
              'arabic_sentence': 'دخلوا الحرم في موسم الحج، وقتلوا الحجاج عند الركن.',
              'caption_chunks': ['دخلوا الحرم', 'في موسم الحج،', 'وقتلوا الحجاج عند الركن.'],
              'shot_type': 'مصلّون عند الحجر الأسود (Pilgrims at the Black Stone)',
              'wikimedia_exact_files': ['File:Coveting the Black Stone.jpg'],
              'wikimedia_queries': ['Black Stone Kaaba pilgrims'],
              'is_night_scene': False},
             {'scene_num': 4,
              'arabic_sentence': 'ثم اقتلعوا الحجر الأسود، وحملوه معهم إلى الأحساء.',
              'caption_chunks': ['ثم اقتلعوا الحجر الأسود،', 'وحملوه معهم', 'إلى الأحساء.'],
              'shot_type': 'خريطة دولة القرامطة في الأحساء (Qarmatian Republic Map)',
              'wikimedia_exact_files': ['File:Qarmatian Republic.png'],
              'wikimedia_queries': ['Qarmatian state al-Ahsa map'],
              'is_night_scene': False},
             {'scene_num': 5,
              'arabic_sentence': 'لم يكن سلباً فحسب، بل إعلاناً أن مكة لم تعد وحدها.',
              'caption_chunks': ['لم يكن سلباً فحسب،', 'بل إعلاناً', 'أن مكة لم تعد وحدها.'],
              'shot_type': 'حصن تاروت في شرق الجزيرة العربية (Tarut Fort, Eastern Arabia)',
              'wikimedia_exact_files': ['File:Tarut Fort, 1950s 01.jpg'],
              'wikimedia_queries': ['Tarut fort Qatif historical'],
              'is_night_scene': False},
             {'scene_num': 6,
              'arabic_sentence': 'بقي الحجر عندهم نحو اثنين وعشرين عاماً، وتوقفت رحلات الحج.',
              'caption_chunks': ['بقي الحجر عندهم', 'نحو اثنين وعشرين عاماً،', 'وتوقفت رحلات الحج.'],
              'shot_type': 'نقش لخروج المحمل من القاهرة إلى مكة سنة 1861 (Dispatching the Mahmal, ILN 1861)',
              'wikimedia_exact_files': ['File:Dispatching the Mahmal, or Holy Carpet, from Cairo to Mecca - ILN '
                                        '1861.jpg'],
              'wikimedia_queries': ['mahmal hajj caravan engraving'],
              'is_night_scene': False},
             {'scene_num': 7,
              'arabic_sentence': 'حاول العباسيون استعادته بالقوة والمال، فلم يجدوا طريقاً.',
              'caption_chunks': ['حاول العباسيون استعادته', 'بالقوة والمال،', 'فلم يجدوا طريقاً.'],
              'shot_type': 'مسكوكة عباسية من عهد المقتدر (Abbasid Coin, Iraq 908-930)',
              'wikimedia_exact_files': ['File:Abbasid Iraq 908 930 Shahi inspired coin.jpg'],
              'wikimedia_queries': ['Abbasid dirham al-Muqtadir coin'],
              'is_night_scene': False},
             {'scene_num': 8,
              'arabic_sentence': 'ثم انكسرت شوكتهم، واحتاجوا إلى شرعية تعيدهم إلى الساحة.',
              'caption_chunks': ['ثم انكسرت شوكتهم،', 'واحتاجوا إلى شرعية', 'تعيدهم إلى الساحة.'],
              'shot_type': 'صفحة من مخطوط عن الحج في مجموعة خليلي (Khalili Hajj Manuscript)',
              'wikimedia_exact_files': ['File:Khalili Collection Hajj and Arts of Pilgrimage Mss 1025 fol 18b.jpg'],
              'wikimedia_queries': ['Khalili hajj manuscript'],
              'is_night_scene': False},
             {'scene_num': 9,
              'arabic_sentence': 'وفي 951 أُعيد الحجر إلى مكة مُشظّى، فجُمع في إطار من فضة.',
              'caption_chunks': ['وفي 951 أُعيد الحجر', 'إلى مكة مُشظّى،', 'فجُمع في إطار من فضة.'],
              'shot_type': 'تعطير الحجر الأسود داخل الإطار الفضي (Perfuming the Black Stone)',
              'wikimedia_exact_files': ['File:Perfuming the Black Stone (2025).jpg'],
              'wikimedia_queries': ['Black Stone silver frame Kaaba'],
              'is_night_scene': False},
             {'scene_num': 10,
              'arabic_sentence': 'حادثة غيّرت تاريخ الحرم، ولا يعرفها كثيرون.',
              'caption_chunks': ['حادثة غيّرت تاريخ الحرم،', 'ولا يعرفها كثيرون.'],
              'shot_type': 'صورة تاريخية للكعبة حوالي 1880 (Kaaba, photograph ca. 1880)',
              'wikimedia_exact_files': ['File:Edited Khalili Collection Hajj and Arts of Pilgrimage arc.pp 0211.04 '
                                        'The Kaaba photo by M Sadiq Bey ca. 1880-ccbysa3.0.jpg'],
              'wikimedia_queries': ['Kaaba 1880 photograph Sadiq Bey'],
              'is_night_scene': False}]},
 {'topic_id': 'sagrajas_zallaqa_1086',
  'legacy_id': 'sagrajas_zallaqa',
  'title': 'معركة الزلاقة 1086: كيف أوقف المرابطون زحف ألفونسو السادس؟ #التاريخ_الإسلامي #shorts',
  'historical_metadata': {'event_name': 'معركة الزلاقة (الساجراس) بين المرابطين وملوك الطوائف من جهة وألفونسو السادس '
                                        'ملك قشتالة وليون من جهة أخرى',
                          'historical_period': 'القرن الخامس الهجري / الحادي عشر الميلادي (12 رجب 479 هـ / 23 أكتوبر '
                                               '1086 م)',
                          'key_figures': ['يوسف بن تاشفين أمير المرابطين (ت. 500 هـ / 1106 م)',
                                          'المعتمد بن عباد صاحب إشبيلية (ت. 488 هـ / 1095 م)',
                                          'ألفونسو السادس ملك قشتالة وليون (ت. 1109 م)',
                                          'سير بن أبي بكر القائد المرابطي'],
                          'verified_facts': ['سقطت طليطلة في يد ألفونسو السادس سنة 478 هـ / 1085 م، فطلب ملوك '
                                             'الطوائف النجدة من أمير المرابطين يوسف بن تاشفين.',
                                             'عبر يوسف بن تاشفين البحر إلى الأندلس سنة 479 هـ / 1086 م على رأس جيشه، '
                                             'والتقى بملوك الطوائف قرب الجزيرة الخضراء ثم ساروا جميعاً نحو بطليوس.',
                                             'وقعت المعركة في 12 رجب 479 هـ / 23 أكتوبر 1086 م قرب بطليوس، وسُمّيت '
                                             'الزلاقة لزلقة الخيل في الدماء على أرض المعركة.',
                                             'صمد قلب الجيش المرابطي بقيادة يوسف بن تاشفين أمام هجوم ألفونسو، ثم '
                                             'التفّت ميمنة المرابطين بقيادة سير بن أبي بكر حول جيش قشتالة وأُخذ '
                                             'معسكره.',
                                             'نجا ألفونسو السادس بجرح بالغ في فخذه مع نفر قليل من فرسانه، وعاد يوسف '
                                             'بن تاشفين إلى المغرب بعد المعركة ثم عاد إلى الأندلس لاحقاً سنة 483 هـ '
                                             '/ 1090 م.'],
                          'historiographical_notes': 'تتفق المصادر الإسلامية (ابن عذاري وابن أبي زرع والحلل الموشية) '
                                                     'والمصادر القشتالية (Historia Silense وChronicon Mundi) على '
                                                     'وقوع المعركة وهزيمة جيش ألفونسو، وتختلف في تقدير أعداد '
                                                     'المقاتلين اختلافاً كبيراً، لذلك تُعرض الأرقام في الحلقة على '
                                                     'أنها تقديرات لا حقائق قطعية.',
                          'primary_and_secondary_sources': ['ابن عذاري المراكشي (ت. بعد 712 هـ): البيان المغرب في '
                                                            'أخبار الأندلس والمغرب، تحقيق كولان وليفي بروفنسال، '
                                                            'بيروت.',
                                                            'ابن أبي زرع الفاسي (ت. نحو 741 هـ): الأنيس المطرب بروض '
                                                            'القرطاس في أخبار المغرب.',
                                                            'مجهول المؤلف: الحلل الموشية في ذكر الأخبار المراكشية، '
                                                            'تحقيق سهيل زكار.',
                                                            'Historia Silense (تاريخ سيلنس، القرن الثاني عشر '
                                                            'الميلادي): الفصل الخاص بمعركة الزلاقة.'],
                          'visual_disclosure': 'المشاهد البصرية تعرض صوراً فوتوغرافية للمعالم الباقية (أسوار بطليوس، '
                                               'قنطرة المرية، جامع إشبيلية وبرجها، قلعة الجزيرة الخضراء) وصفحات '
                                               'مخطوطات عربية محفوظة في المتاحف، إضافة إلى لوحات ومخطوطات من الملكية '
                                               'العامة.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة واسعة لأسوار طليطلة القديمة (Wide Establishing Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'في سنة ثمان وسبعين وأربعمئة، سقطت طليطلة، وارتجفت الأندلس كلها.',
              'caption_chunks': ['في سنة ٤٧٨ هـ (١٠٨٥ م):', 'سقطت طليطلة في يد ألفونسو', 'وارتجفت الأندلس كلها!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Toledo Alcazar walls Spain', 'medieval castle Spain', 'stone wall masonry']},
             {'scene_num': 2,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة عربية قديمة (Manuscript Close-Up)',
              'is_night_scene': False,
              'arabic_sentence': 'فاستنجد المعتمد بن عباد صاحب إشبيلية بأمير المرابطين يوسف بن تاشفين.',
              'caption_chunks': ['فاستنجد المعتمد بن عباد', 'بأمير المرابطين يوسف بن تاشفين', 'ضد قشتالة!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Arabic manuscript page Andalus',
                                    'Arabic manuscript page',
                                    'Quran manuscript page']},
             {'scene_num': 3,
              'shot_type': 'لقطة بحرية لمضيق جبل طارق (Sea Crossing Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وعبر يوسف البحر بجيشه إلى الأندلس، والتقى بملوك الطوائف.',
              'caption_chunks': ['وعبر يوسف بن تاشفين البحر', 'بجيشه المرابطي إلى الأندلس', 'والتقى بملوك الطوائف!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Strait of Gibraltar view', 'old map Mediterranean', 'medieval castle Spain']},
             {'scene_num': 4,
              'shot_type': 'لقطة واسعة لسهل قرب بطليوس (Wide Plain Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وسار الجيش نحو بطليوس، وعاد ألفونسو مسرعاً ليوقفهم.',
              'caption_chunks': ['وسار الجيش المشترك نحو بطليوس', 'وعاد ألفونسو السادس مسرعاً', 'ليوقف زحفهم!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Badajoz Spain landscape', 'medieval castle Spain', 'stone wall masonry']},
             {'scene_num': 5,
              'shot_type': 'لقطة جوية لساحة معركة مفتوحة (Aerial Battlefield Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي الثاني عشر من رجب، اصطدم الجيشان في سهل الزلاقة.',
              'caption_chunks': ['في ١٢ رجب ٤٧٩ هـ (٢٣ أكتوبر ١٠٨٦ م):',
                                 'اصطدم الجيشان في سهل الزلاقة',
                                 'قرب بطليوس!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['medieval battlefield plain Spain',
                                    'medieval battle painting',
                                    'Ottoman miniature battle scene']},
             {'scene_num': 6,
              'shot_type': 'لقطة قريبة لفرسان في معركة (Cavalry Charge Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي البداية كسر هجوم ألفونسو ميمنة الجيش الأندلسي.',
              'caption_chunks': ['وفي البداية كسر هجوم ألفونسو', 'ميمنة الجيش الأندلسي', 'وأصابها باضطراب شديد!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['medieval knights battle painting',
                                    'medieval cavalry painting',
                                    'medieval battle painting']},
             {'scene_num': 7,
              'shot_type': 'لقطة متوسطة لكتيبة مشاة صامدة (Infantry Formation Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن قلب الجيش المرابطي ثبت كالجبل ولم يتراجع.',
              'caption_chunks': ['لكن قلب الجيش المرابطي', 'بقيادة يوسف بن تاشفين', 'ثبت كالجبل ولم يتراجع!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Almoravid army illustration',
                                    'medieval battle painting',
                                    'medieval cavalry painting']},
             {'scene_num': 8,
              'shot_type': 'لقطة واسعة لهجوم التفافي على المعسكر (Flanking Attack Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ثم التفّت ميمنة المرابطين حول جيش قشتالة وسقط معسكره.',
              'caption_chunks': ['ثم التفّت ميمنة المرابطين',
                                 'بقيادة سير بن أبي بكر حول الجيش',
                                 'وسقط معسكر قشتالة في أيديهم!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['medieval camp tents battle',
                                    'medieval battle painting',
                                    'Ottoman miniature battle scene']},
             {'scene_num': 9,
              'shot_type': 'لقطة قريبة لسيف قديم ودرع على أرض المعركة (Aftermath Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ونجا ألفونسو بجرح بالغ في فخذه، وسُمّيت الزلاقة لزلقة الخيل.',
              'caption_chunks': ['ونجا ألفونسو بجرح بالغ في فخذه',
                                 'مع نفر قليل من فرسانه',
                                 'وسُمّيت الزلاقة لزلقة الخيل في الدماء!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['medieval sword museum', 'medieval battle painting', 'stone wall masonry']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لبرج إشبيلية الذهبي وقت الغروب (Finale Sunset Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وهكذا أوقفت الزلاقة زحف قشتالة، وبدأ عصر المرابطين. اشترك الآن.',
              'caption_chunks': ['وهكذا أوقفت الزلاقة زحف قشتالة',
                                 'وبدأ عصر المرابطين في الأندلس!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Torre del Oro Seville sunset',
                                    'medieval castle Spain',
                                    'mosque minaret Morocco']}]},
 {'topic_id': 'fatima_al_fihri_qarawiyyin_859',
  'legacy_id': 'fatima_al_fihri_qarawiyyin',
  'title': 'فاطمة الفهرية وجامع القرويين: امرأة أسست أقدم جامعة في العالم؟ #التاريخ_الإسلامي #shorts',
  'historical_metadata': {'event_name': 'تأسيس جامع القرويين في فاس على يد فاطمة بنت محمد الفهرية سنة 245 هـ / 859 م',
                          'historical_period': 'القرن الثالث الهجري / التاسع الميلادي (عهد الدولة الإدريسية في '
                                               'المغرب)',
                          'key_figures': ['فاطمة بنت محمد الفهرية (القرن الثالث الهجري)',
                                          'مريم بنت محمد الفهرية أختها (مؤسسة جامع الأندلسيين)',
                                          'الإدريسيان: يحيى بن محمد بن إدريس وعلي بن محمد بن إدريس'],
                          'verified_facts': ['قدمت أسرة الفهرية من القيروان إلى فاس في القرن الثالث الهجري، وكان '
                                             'أبوها محمد بن عبد الله تاجراً موسراً.',
                                             'توفّي أبوها وترك لها ولأختها مريم مالاً، فوقفت فاطمة مالها على بناء '
                                             'جامع القرويين سنة 245 هـ / 859 م، ووقفت مريم مالها على بناء جامع '
                                             'الأندلسيين في العام نفسه.',
                                             'ذكر المؤرخون المتأخرون أن فاطمة صامت طوال مدة البناء وأشرفت عليه '
                                             'بنفسها.',
                                             'تحوّل جامع القرويين إلى مركز تعليمي كبير في الغرب الإسلامي، دُرّس فيه '
                                             'الفقه المالكي واللغة والرياضيات والفلك والطب، وارتبطت به مكتبة عريقة.',
                                             'يعد جامع القرويين من أقدم المؤسسات التعليمية التي ما زالت قائمة في '
                                             'العالم، وقد أعيد ترميم مكتبته وافتتاحها سنة 2016 م.'],
                          'historiographical_notes': 'الأساس التاريخي الموثق هو وقف فاطمة الفهرية مالها على بناء '
                                                     'الجامع سنة 245 هـ كما يذكره ابن أبي زرع. أما تفاصيل صيامها '
                                                     'وإشرافها اليومي على البناء فمصدرها الأصلي مؤرخ متأخر هو '
                                                     'الجزنائي في «زهرة الآس» (القرن الثامن الهجري)، وتُعرض في '
                                                     'الحلقة على أنها رواية متأخرة لا خبر معاصر.',
                          'primary_and_secondary_sources': ['ابن أبي زرع الفاسي (ت. نحو 741 هـ): الأنيس المطرب بروض '
                                                            'القرطاس في أخبار المغرب، الرباط.',
                                                            'علي الجزنائي (ت. بعد 726 هـ): زهرة الآس في بناء مدينة '
                                                            'فاس، تحقيق عبد الوهاب بن منصور، الرباط.',
                                                            'محمد بن عباد الرندي؟ (لا)؛ انظر: عبد الهادي التازي: '
                                                            'جامع القرويين، بيروت 1972.',
                                                            'اليونسكو ومكتبة القرويين: تقارير ترميم المكتبة '
                                                            'وافتتاحها سنة 2016 م.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية لجامع القرويين ومئذنته وصحنه ومكتبته '
                                               'في فاس، وصفحات مخطوطات فقهية مالكية من المجموعات المفتوحة، دون أي '
                                               'تمثيل تخيلي لشخصية فاطمة الفهرية.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة واسعة لمدينة فاس القديمة (Wide Establishing Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'في قلب فاس، يقف جامع القرويين شاهداً على امرأة غيّرت العلم.',
              'caption_chunks': ['في قلب مدينة فاس القديمة:',
                                 'يقف جامع القرويين شاهداً',
                                 'على قصة امرأة غيّرت تاريخ العلم!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Fes el Bali medina view', 'mosque minaret Morocco', 'mosque courtyard Morocco']},
             {'scene_num': 2,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة (Manuscript Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'قدمت أسرتها من القيروان إلى فاس، وكان أبوها تاجراً موسراً.',
              'caption_chunks': ['قدمت أسرة الفهرية من القيروان', 'إلى مدينة فاس', 'وكان أبوها تاجراً موسراً!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan Great Mosque Tunisia',
                                    'mosque courtyard Morocco',
                                    'mosque minaret Morocco']},
             {'scene_num': 3,
              'shot_type': 'لقطة معمارية لباب جامع قديم (Architectural Door Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وتوفّي أبوها وترك لها ولأختها مالاً، فأوقفته فاطمة على جامع.',
              'caption_chunks': ['وتوفّي أبوها وترك لها ولأختها مريم مالاً',
                                 'فقررت فاطمة أن توقف مالها',
                                 'على بناء جامع لله!'],
              'wikimedia_exact_files': ['File:Qarawiyyin sahn pavilion.jpg', 'File:Karouine Mosque Fez Morocco.jpg'],
              'wikimedia_queries': ['carved wooden door mosque Morocco',
                                    'carved door Morocco',
                                    'stone wall masonry']},
             {'scene_num': 4,
              'shot_type': 'لقطة واسعة لبناء قيد الإنشاء (Construction Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي سنة خمس وأربعين ومئتين، بدأ بناء جامع القرويين.',
              'caption_chunks': ['في سنة ٢٤٥ هـ (٨٥٩ م):', 'بدأ بناء جامع القرويين', 'وبدأت حكاية مدينة من العلم!'],
              'wikimedia_exact_files': ['File:جامع القرويين بفاس (28447).jpg',
                                        'File:Karouine Mosque Fez Morocco.jpg'],
              'wikimedia_queries': ['mosque construction illustration', 'stone wall masonry', 'carved door Morocco']},
             {'scene_num': 5,
              'shot_type': 'لقطة متوسطة لعمال بناء بالحجر (Masonry Work Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وتذكر رواية متأخرة أن فاطمة صامت طوال البناء وأشرفت عليه.',
              'caption_chunks': ['وتذكر رواية متأخرة:', 'أن فاطمة صامت طوال البناء', 'وأشرفت عليه بنفسها!'],
              'wikimedia_exact_files': ['File:Fountain in Kairaouine Mosque.jpg',
                                        'File:جامع القرويين بفاس (86991).jpg'],
              'wikimedia_queries': ['stone masonry workers historic', 'stone wall masonry', 'carved door Morocco']},
             {'scene_num': 6,
              'shot_type': 'لقطة واسعة لصحن الجامع وأقواسه (Courtyard Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ووقفت أختها مريم مالها على جامع الأندلسيين في العام نفسه.',
              'caption_chunks': ['ووقفت أختها مريم مالها',
                                 'على بناء جامع الأندلسيين',
                                 'فصار لفاس جامعان في عام واحد!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Qarawiyyin courtyard Fes',
                                    'mosque courtyard Morocco',
                                    'mosque minaret Morocco']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمئذنة الجامع المربعة (Minaret Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وتحول القرويين إلى مركز للفقه واللغة والرياضيات.',
              'caption_chunks': ['وتحول القرويين إلى مركز تعليمي كبير',
                                 'يُدرّس فيه الفقه واللغة',
                                 'والرياضيات والفلك!'],
              'wikimedia_exact_files': ['File:Minaret of the Al-Qarawiyyin Mosque.jpg',
                                        'File:Qarawiyyin sahn pavilion.jpg'],
              'wikimedia_queries': ['Qarawiyyin minaret Fes', 'mosque minaret Morocco', 'mosque courtyard Morocco']},
             {'scene_num': 8,
              'shot_type': 'لقطة قريبة لكتب ومخطوطات في مكتبة (Library Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وارتبطت به مكتبة عريقة حافظت على مخطوطات نادرة قروناً.',
              'caption_chunks': ['وارتبطت بالجامع مكتبة عريقة', 'حافظت على مخطوطات نادرة', 'قروناً طويلة!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Qarawiyyin library interior',
                                    'Quran manuscript page',
                                    'Arabic manuscript page']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمخطوطة فقهية مذهبة (Illuminated Manuscript Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ويعد القرويين من أقدم المؤسسات التعليمية الباقية.',
              'caption_chunks': ['ويعد جامع القرويين', 'من أقدم المؤسسات التعليمية', 'التي ما زالت قائمة حتى اليوم!'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['illuminated Quran manuscript page',
                                    'Quran manuscript page',
                                    'Arabic manuscript page']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لمدينة فاس عند الغروب (Finale Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ومن وقف امرأة واحدة خرج قرون من العلماء. اشترك الآن.',
              'caption_chunks': ['ومن وقف امرأة واحدة',
                                 'خرج قرون من العلماء!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': ['File:جامع القرويين بفاس (51704).jpg',
                                        'File:Minaret of the Al-Qarawiyyin Mosque.jpg'],
              'wikimedia_queries': ['Fes Morocco sunset panorama',
                                    'mosque minaret Morocco',
                                    'mosque courtyard Morocco']}]},
 {'topic_id': 'al_biruni_earth_radius_nandana',
  'legacy_id': 'al_biruni_earth_radius',
  'title': 'البيروني: كيف قاس نصف قطر الأرض من قمة جبل قبل ألف عام؟ #التاريخ_الإسلامي #shorts',
  'historical_metadata': {'event_name': 'قياس أبو الريحان البيروني نصف قطر الأرض من جبل قرب ناندنة في بلاد الهند',
                          'historical_period': 'القرن الخامس الهجري / الحادي عشر الميلادي (العهد الغزنوي)',
                          'key_figures': ['أبو الريحان محمد بن أحمد البيروني (362–440 هـ / 973–1048 م)',
                                          'السلطان محمود بن سبكتكين الغزنوي (ت. 421 هـ / 1030 م)',
                                          'مسعود بن محمود الغزنوي (ت. 432 هـ / 1041 م)'],
                          'verified_facts': ['وُلد البيروني في مدينة كاث بمنطقة خوارزم سنة 362 هـ / 973 م، وعمل في '
                                             'بلاط الخوارزمشاهيين ثم في بلاط الغزنويين.',
                                             'رافق حملات السلطان محمود الغزنوي إلى الهند، وألّف كتاب «تحقيق ما للهند '
                                             'من مقولة مقبولة في العقل أو مرذولة» وصف فيه علوم الهند وعاداتها.',
                                             'قاس البيروني نصف قطر الأرض من قمة جبل قرب ناندنة في سلسلة جبال سالت '
                                             'رينج، وذلك بقياس زاوية انخفاض الأفق من القمة ومعرفة ارتفاع الجبل.',
                                             'بلغت نتيجة قياسه نحو 6339 كيلومتراً، وهي قريبة جداً من نصف القطر '
                                             'الحقيقي للأرض الذي يبلغ نحو 6371 كيلومتراً، بخطأ أقل من واحد في المئة.',
                                             'ألّف كتاب «تحديد نهايات الأماكن لتصحيح مسافات المساكن» و«القانون '
                                             'المسعودي» في الفلك والجغرافيا الرياضية.'],
                          'historiographical_notes': 'طريقة البيروني في قياس نصف قطر الأرض موثقة في كتبه الفلكية '
                                                     'نفسها، ويعرضها المؤرخون المعاصرون للعلوم العربية بوصفها '
                                                     'تطبيقاً دقيقاً لعلم المثلثات. أما مكان القياس بالتحديد (ناندنة '
                                                     'في سلسلة سالت رينج) فيستند إلى ذكر البيروني لناندنة في «تحديد '
                                                     'نهايات الأماكن» وإلى دراسات الباحثين المعاصرين.',
                          'primary_and_secondary_sources': ['أبو الريحان البيروني (ت. 440 هـ): تحديد نهايات الأماكن '
                                                            'لتصحيح مسافات المساكن، تحقيق ب. بولغاكوف، بيروت.',
                                                            'أبو الريحان البيروني: القانون المسعودي في الهيئة '
                                                            'والنجوم، حيدر آباد الدكن.',
                                                            'أبو الريحان البيروني: تحقيق ما للهند من مقولة مقبولة في '
                                                            'العقل أو مرذولة، تحقيق إدوارد ساخاو.',
                                                            'S. H. Nasr: An Introduction to Islamic Cosmological '
                                                            'Doctrines, Harvard University Press.',
                                                            'Jamil Ragep: «al-Bīrūnī», in The Biographical '
                                                            'Encyclopaedia of Astronomers, Springer.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً لجبال سالت رينج ومناظر طبيعية ومخطوطات فلكية '
                                               'عربية وأدوات رصد محفوظة في المتاحف، مع رسوم توضيحية تاريخية من '
                                               'الملكية العامة لزاوية الأفق.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة واسعة لجبال عند الفجر (Wide Mountain Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'قبل ألف عام، وقف عالم مسلم على قمة جبل ليحسب حجم الأرض.',
              'caption_chunks': ['قبل ألف عام تقريباً:',
                                 'وقف عالم مسلم على قمة جبل',
                                 'ليحسب حجم الكرة الأرضية بعصا وزاوية!'],
              'wikimedia_exact_files': ['File:Fort Nandana ruins.JPG'],
              'wikimedia_queries': ['Salt Range Pakistan mountains', 'old map Mediterranean', 'brass astrolabe']},
             {'scene_num': 2,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة فلكية (Manuscript Close-Up)',
              'is_night_scene': False,
              'arabic_sentence': 'هو أبو الريحان البيروني، وُلد في خوارزم سنة اثنتين وستين وثلاثمئة.',
              'caption_chunks': ['هو أبو الريحان البيروني:', 'وُلد في خوارزم', 'سنة ٣٦٢ هـ (٩٧٣ م)!'],
              'wikimedia_exact_files': ['File:Lunar phases al-Biruni.jpg'],
              'wikimedia_queries': ['Arabic astronomy manuscript',
                                    'Arabic manuscript page',
                                    'Quran manuscript page']},
             {'scene_num': 3,
              'shot_type': 'لقطة واسعة لمدينة قديمة في آسيا الوسطى (Historic City Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وعمل في بلاط الغزنويين، ورافق حملاتهم إلى بلاد الهند.',
              'caption_chunks': ['وعمل في بلاط الخوارزمشاهيين', 'ثم في بلاط الغزنويين', 'ورافق حملاتهم إلى الهند!'],
              'wikimedia_exact_files': ['File:Ghazni City during 1839-42.jpg'],
              'wikimedia_queries': ['Khiva Khwarezm old city', 'carved door Morocco', 'old map Mediterranean']},
             {'scene_num': 4,
              'shot_type': 'لقطة متوسطة لأدوات رصد فلكية قديمة (Scientific Instruments Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وهناك قاس ارتفاع الجبل، ثم زاوية انخفاض الأفق من قمته.',
              'caption_chunks': ['وهناك استخدم طريقة عبقرية:', 'قاس ارتفاع الجبل', 'ثم زاوية انخفاض الأفق من قمته!'],
              'wikimedia_exact_files': ['File:Le Musée Paul Dupuy - Astrolabe de type quadrant - Anvers, 1579 Laiton '
                                        'gravé - Adrian descroliere - Inv.18087.jpg'],
              'wikimedia_queries': ['antique astrolabe quadrant museum',
                                    'brass astrolabe',
                                    'Arabic astronomy manuscript']},
             {'scene_num': 5,
              'shot_type': 'لقطة توضيحية لزاوية الأفق على قمة جبل (Diagram Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وبهذين القياسين حسب نصف قطر الأرض بحساب مثلثي.',
              'caption_chunks': ['وبهذه الزاوية وارتفاع الجبل', 'حسب نصف قطر الأرض', 'بحساب مثلثي دقيق!'],
              'wikimedia_exact_files': ['File:Curvature of the Earth.png'],
              'wikimedia_queries': ['horizon dip angle diagram', 'old map Mediterranean', 'brass astrolabe']},
             {'scene_num': 6,
              'shot_type': 'لقطة قريبة لرقم مكتوب بمخطوطة (Number Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'فكانت نتيجته ستة آلاف وثلاثمئة وتسعة وثلاثين كيلومتراً.',
              'caption_chunks': ['فكانت نتيجته نحو', '٦٣٣٩ كيلومتراً', 'لنصف قطر الأرض!'],
              'wikimedia_exact_files': ['File:Kašf al-haqā’iq fī hisāb al-daraj wa-al-daqā’iq.png'],
              'wikimedia_queries': ['Arabic numerals manuscript mathematics',
                                    'Arabic mathematics manuscript',
                                    'Arabic manuscript page']},
             {'scene_num': 7,
              'shot_type': 'لقطة واسعة للأرض من ارتفاع (Aerial Earth Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'والقياس الحديث يقول إنها ستة آلاف وثلاثمئة وواحد وسبعين.',
              'caption_chunks': ['والقياس الحديث يقول:',
                                 'نصف قطر الأرض نحو ٦٣٧١ كيلومتراً',
                                 'أي بخطأ أقل من واحد بالمئة!'],
              'wikimedia_exact_files': ['File:View of Earth from RITCHIE-1 high-altitude balloon, Rochester '
                                        'Institute of Technology.jpg'],
              'wikimedia_queries': ['Earth curvature horizon aerial', 'old map Mediterranean', 'brass astrolabe']},
             {'scene_num': 8,
              'shot_type': 'لقطة قريبة لكتاب مخطوط مفتوح (Book Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ودوّن البيروني طريقته في كتاب «تحديد نهايات الأماكن».',
              'caption_chunks': ['ودوّن البيروني طريقته',
                                 'في كتابه «تحديد نهايات الأماكن»',
                                 'لتصحيح مسافات المساكن!'],
              'wikimedia_exact_files': ['File:Albiruni Alahwaz.png'],
              'wikimedia_queries': ['Kitab al-Tafhim Biruni manuscript', 'al-Biruni book page Arabic']},
             {'scene_num': 9,
              'shot_type': 'لقطة واسعة لخريطة قديمة (Map Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ولم يتوقف عند الأرض، فقد نقد بطليموس في «القانون المسعودي».',
              'caption_chunks': ['ولم يتوقف عند الأرض:', 'فقد ناقش حركتها', 'ونقد بطليموس في القانون المسعودي!'],
              'wikimedia_exact_files': ["File:Burney MS 111 f105v-f106r Ptolemy's World Map 1420.jpg"],
              'wikimedia_queries': ['old map arabic', 'old map Mediterranean', 'Arabic manuscript page']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لغروب الشمس على الجبال (Finale Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'عالم واحد سبق عصره بألف عام. اشترك الآن.',
              'caption_chunks': ['عالم واحد بعصا وزاوية',
                                 'سبق عصره بألف عام!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': ['File:Mountains-sunset-clouds-silhouette (23958528099).jpg'],
              'wikimedia_queries': ['sunset over mountains silhouette',
                                    'old map Mediterranean',
                                    'brass astrolabe']}]},
 {'topic_id': 'ibn_khaldun_meets_timur_1401',
  'legacy_id': 'ibn_khaldun_timur',
  'title': 'ابن خلدون أمام تيمور لنك: لقاء المؤرخ والفاتح أمام دمشق! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'لقاء ابن خلدون مع تيمور لنك في حصار دمشق',
                          'historical_period': 'سنة 803 هـ / 1401 م (أوائل القرن الخامس عشر الميلادي)',
                          'key_figures': ['عبد الرحمن بن خلدون (732-808 هـ / 1332-1406 م)',
                                          'تيمور لنك (736-807 هـ / 1336-1405 م)',
                                          'السلطان المملوكي فرج بن برقوق (ت. 815 هـ / 1412 م)'],
                          'verified_facts': ['رافق ابن خلدون سنة 1401 م حملة السلطان المملوكي فرج بن برقوق إلى الشام '
                                             'لمواجهة تيمور الذي حاصر دمشق.',
                                             'سجّل ابن خلدون لقاءاته بتيمور بنفسه في سيرته «التعريف بابن خلدون '
                                             'ورحلته غرباً وشرقاً».',
                                             'أنزل ابن خلدون من سور دمشق بحبل للتفاوض مع تيمور، ثم دارت بينهما سلسلة '
                                             'لقاءات سأله فيها تيمور عن أحوال بلاد المغرب.',
                                             'كتب ابن خلدون تقريراً عن تاريخ التتار وعن شخصية تيمور، وأرسله إلى حكام '
                                             'فاس المرينيين.',
                                             'احترقت دمشق بعد رحيل ابن خلدون عنها في أثناء الحصار سنة 1401 م.'],
                          'historiographical_notes': 'تفاصيل الحوار ومجرياته مصدرها ابن خلدون نفسه في «التعريف»، '
                                                     'فتُنسب إليه بصيغة «يروي ابن خلدون» ولا تُعرض كرواية محايدة. '
                                                     'أما تاريخ سقوط دمشق سنة 1401 م فمتفق عليه في المصادر المملوكية '
                                                     'والفارسية.',
                          'primary_and_secondary_sources': ['ابن خلدون: التعريف بابن خلدون ورحلته غرباً وشرقاً، '
                                                            'تحقيق محمد بن تاويت الطنجي، القاهرة.',
                                                            'ابن خلدون: كتاب العبر وديوان المبتدأ والخبر (المقدمة).',
                                                            'ابن حجر العسقلاني: إنباء الغمر بأبناء العمر (أحداث سنة '
                                                            '803 هـ).',
                                                            'المقريزي: السلوك لمعرفة دول الملوك.',
                                                            'Walter J. Fischel: Ibn Khaldun and Tamerlane, '
                                                            'University of California Press, 1952.', "نسخة رقمية من «التعريف بابن خلدون ورحلته غرباً وشرقاً» على أرشيف الإنترنت: https://archive.org/details/Rihlat.Ibn.Khaldoun"],
                          'visual_disclosure': 'المشاهد تعرض صفحات بخط ابن خلدون من نسخة «المقدمة» المحفوظة في مكتبة '
                                               'عاطف أفندي، ومنمنمات فارسية ومغولية من القرن الخامس عشر فصاعداً تصور '
                                               'تيمور وحصار دمشق، وكلها من الملكية العامة أو بترخيص حر، وهي تصوير '
                                               'لاحق للحدث وليست معاصرة له.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة بخط المؤلف (Autograph Manuscript Close-Up)',
              'is_night_scene': False,
              'arabic_sentence': 'في سنة ثمانمئة وثلاث، وقف أعظم مؤرخ عربي أمام تيمور لنك.',
              'caption_chunks': ['في سنة ٨٠٣ هـ (١٤٠١ م):', 'وقف أعظم مؤرخ عربي', 'أمام تيمور لنك!'],
              'wikimedia_exact_files': ['File:Ibn Khaldūn autograph, al-Muqaddima, MS Atıf Efendi 1936, f. 7a.png',
                                        'File:Handwriting of Ibn Khaldūn, al-Muqaddima, MS Atıf Efendi 1936, f. '
                                        '7a.png'],
              'wikimedia_queries': ['Ibn Khaldun autograph Muqaddima',
                                    'Muqaddima manuscript Atif Efendi',
                                    'Ibn Khaldun handwriting']},
             {'scene_num': 2,
              'shot_type': 'لقطة لصفحة عنوان من المقدمة (Title Page Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'هو ابن خلدون، صاحب «المقدمة» ومؤسس علم العمران البشري.',
              'caption_chunks': ['هو ابن خلدون', 'صاحب «المقدمة»', 'ومؤسس علم العمران البشري!'],
              'wikimedia_exact_files': ["File:Ibn Chaldun.JPG"],
              'wikimedia_queries': ['Ibn Khaldun portrait', 'Muqaddima manuscript page', 'Ibn Khaldun book']},
             {'scene_num': 3,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة عربية (Arabic Manuscript Page)',
              'is_night_scene': False,
              'arabic_sentence': 'رافق حملة السلطان المملوكي فرج بن برقوق إلى دمشق.',
              'caption_chunks': ['رافق حملة السلطان فرج بن برقوق', 'إلى دمشق', 'سنة ٨٠٣ هـ!'],
              'wikimedia_exact_files': ['File:Handwriting of Ibn Khaldūn, al-Muqaddima, MS Atıf Efendi 1936, f. '
                                        '7a.png',
                                        'File:Ibn Khaldūn autograph, al-Muqaddima, MS Atıf Efendi 1936, f. 7a.png'],
              'wikimedia_queries': ['Mamluk Sultan Faraj', 'Arabic historical manuscript', 'Damascus old city']},
             {'scene_num': 4,
              'shot_type': 'لقطة لمنمنمة تصور تيمور (Timur Miniature Portrait)',
              'is_night_scene': False,
              'arabic_sentence': 'وكان تيمور قد حاصر دمشق بجيشه، فخاف الناس وطلبوا الأمان.',
              'caption_chunks': ['وكان تيمور قد حاصر دمشق', 'فخاف الناس', 'وطلبوا الأمان!'],
              'wikimedia_exact_files': ['File:Timur (earliest known portrait), Timurid genealogy, 1405-1409, '
                                        'Samarkand (TSMK, H2152).jpg',
                                        'File:Timur seated (earliest known portrait), Timurid genealogy, 1405-1409, '
                                        'Samarkand (TSMK, H2152).jpg'],
              'wikimedia_queries': ['Timur portrait Timurid genealogy',
                                    'Timur seated portrait',
                                    'Tamerlane miniature']},
             {'scene_num': 5,
              'shot_type': 'لقطة لمنمنمة حصار مدينة (Siege Miniature Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'فأنزل ابن خلدون من سور المدينة بحبل ليتفاوض مع تيمور.',
              'caption_chunks': ['فأنزل ابن خلدون من السور', 'بحبل', 'ليتفاوض مع تيمور!'],
              'wikimedia_exact_files': ["File:Battle between Timur and Toqtamish Khan in 18 June 1391. Zafarnama of 1436, facing folios 208v-207r.jpg"],
              'wikimedia_queries': ['Zafarnama Timur Damascus', 'Timur miniature siege', 'Behzad Timur']},
             {'scene_num': 6,
              'shot_type': 'لقطة لمنمنمة لقاء بين حاكم وعالم (Meeting Miniature Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وسجّل ابن خلدون في سيرته «التعريف» سلسلة لقاءات مع تيمور.',
              'caption_chunks': ['وسجّل في سيرته «التعريف»', 'سلسلة لقاءات', 'مع تيمور لنك!'],
              'wikimedia_exact_files': ['File:Behzad timur egyptian.jpg',
                                        'File:Portret van Timur, ook wel genoemd Tamerlan, RP-T-00-3186-1B.jpg'],
              'wikimedia_queries': ['Timur meeting miniature', 'Timur portrait drawing', 'Timur and scholars']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمنمنمة بلاط شرقي (Court Miniature Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'سأله تيمور بالتفصيل عن بلاد المغرب وأحوال ملوكها.',
              'caption_chunks': ['سأله تيمور بالتفصيل', 'عن بلاد المغرب', 'وأحوال ملوكها!'],
              'wikimedia_exact_files': ['File:Timur, 1630 artist, India.jpg',
                                        'File:"Sultan Bayazid before Timur", Folio from an Akbarnama (History of '
                                        'Akbar) MET ISL96.jpg'],
              'wikimedia_queries': ['Sultan Bayazid before Timur Akbarnama',
                                    'Timur court miniature',
                                    'Timur India portrait']},
             {'scene_num': 8,
              'shot_type': 'لقطة قريبة لمنمنمة تيمور على العرش (Timur Enthroned Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وكتب تقريراً عن تاريخ التتار وشخصية تيمور أرسله لحكام فاس.',
              'caption_chunks': ['وكتب تقريراً عن التتار', 'وعن شخصية تيمور', 'أرسله لحكام فاس!'],
              'wikimedia_exact_files': ["File:Timur in his yurt. Zafarnama 1436.jpg"],
              'wikimedia_queries': ['Timur genealogical portrait Samarkand', 'Tamerlane portrait', 'Timur drawing']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمنمنمة مدينة تحترق (Burning City Miniature)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن دمشق احترقت بعدها، وبقيت روايته شاهداً على اللقاء.',
              'caption_chunks': ['لكن دمشق احترقت بعدها', 'وبقيت روايته', 'شاهداً على اللقاء!'],
              'wikimedia_exact_files': ["File:The defeat of Damascus. Timur watches the flames as the city burns. Ẓafarnāmah, 16th century, Shiraz (British Library, IO Islamic 137), f. 358r.png"],
              'wikimedia_queries': ['Timur Damascus flames Zafarnama',
                                    'Damascus siege miniature',
                                    'Timur burning city']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لصفحة المقدمة بخط المؤلف (Finale Autograph Page)',
              'is_night_scene': False,
              'arabic_sentence': 'فالتقى المؤرخ والفاتح، وبقي التاريخ وحده الحكم! اشترك الآن.',
              'caption_chunks': ['فالتقى المؤرخ والفاتح',
                                 'وبقي التاريخ وحده الحكم!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': ["File:Depiction of Timur granting audience on the occasion of his accession, in the near contemporary Zafarnama (1424-1428), 1467 edition.jpg"],
              'wikimedia_queries': ['Ibn Khaldun Muqaddima autograph',
                                    'Ibn Khaldun portrait',
                                    'Muqaddima manuscript']}]},
 {'topic_id': 'sankore_timbuktu_manuscripts',
  'legacy_id': 'timbuktu_manuscripts',
  'title': 'تمبكتو: مدينة المخطوطات التي كانت الكتب فيها أغلى من الذهب! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'جامع سنكري ومدرسة تمبكتو في عهدي مالي وسنغاي',
                          'historical_period': 'القرنان الثامن والعاشر الهجريان / الرابع عشر والسادس عشر الميلاديان',
                          'key_figures': ['علماء سنكري ومدرسي تمبكتو',
                                          'الحسن الوزان (ليو الأفريقي، ت. نحو 957 هـ / 1550 م)',
                                          'أسكيا محمد الأول حاكم سنغاي (ت. 945 هـ / 1538 م)'],
                          'verified_facts': ['أُسس جامع سنكري في تمبكتو في القرن الرابع عشر أو أوائل الخامس عشر '
                                             'الميلادي وتطور إلى محور تعليمي في المدينة.',
                                             'ازدهرت حركة العلم في تمبكتو في عهد مالي ثم في عهد سنغاي، وتراجعت بعد '
                                             'معركة تونديبي سنة 1591 م.',
                                             'لم تكن مدرسة سنكري جامعة مركزية، بل حلقات لعلماء لكل منهم طلابه، ويروي '
                                             'الحسن الوزان أن سوق الكتب كان من أر بح أسواق المدينة.',
                                             'نسخ الطلاب المخطوطات ليكسبوا رزقهم، وجمع بعض العلماء مكتبات خاصة '
                                             'تجاوزت ألفاً وستمئة مخطوط.',
                                             'شملت المخطوطات الفلك والرياضيات والطب والفقه والتاريخ والأدب، وكُتبت '
                                             'بحروف عربية.'],
                          'historiographical_notes': 'عبارة «جامعة سنكري» شائعة في الكتابات الشعبية، لكن لا دليل على '
                                                     'مؤسسة مركزية منظمة كجامعات أوروبا؛ والمصادر تصف حلقات علماء '
                                                     'متفرقة. وتقديرات عدد المخطوطات الباقية تتفاوت بين مئات الآلاف، '
                                                     'فتُعرض على أنها تقديرات.',
                          'primary_and_secondary_sources': ['الحسن الوزان: وصف أفريقيا (ترجمة عربية).',
                                                            'عبد الرحمن السعدي: تاريخ السودان.',
                                                            'إسحاق بن الحاج: تاريخ الفتاش (تاريخ البحث في علوم '
                                                            'السودان).',
                                                            'John O. Hunwick: Timbuktu and the Songhay Empire, '
                                                            'Brill.',
                                                            'Shamil Jeppie & Souleymane Bachir Diagne (eds): The '
                                                            'Meanings of Timbuktu, HSRC Press.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً لجامع سنكري وجامع جنقريبر في تمبكتو وصفحات من '
                                               'مخطوطات تمبكتو المصورة، مع رسوم وطبوعات تاريخية من القرن التاسع عشر، '
                                               'وكلها من الملكية العامة أو بترخيص حر.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة قريبة لصفحات مخطوطات تمبكتو (Manuscript Pages Close-Up)',
              'is_night_scene': False,
              'arabic_sentence': 'في قلب الصحراء، كانت مدينة تمبكتو تشتري الكتب بأغلى من الذهب.',
              'caption_chunks': ['في قلب الصحراء الكبرى:', 'كانت تمبكتو تشتري الكتب', 'بأغلى من الذهب!'],
              'wikimedia_exact_files': ['File:Timbuktu Manuscript (48522180467).jpg',
                                        'File:Timbuktu-manuscripts-astronomy-mathematics.jpg'],
              'wikimedia_queries': ['Timbuktu manuscripts',
                                    'Timbuktu manuscript astronomy',
                                    'Timbuktu Arabic manuscript']},
             {'scene_num': 2,
              'shot_type': 'لقطة واسعة لجامع سنكري الطيني (Wide Mosque Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي القرن الرابع عشر، أُسس جامع سنكري ليصبح مدرسة علمية.',
              'caption_chunks': ['وفي القرن الرابع عشر', 'أُسس جامع سنكري', 'ليصبح مدرسة علمية!'],
              'wikimedia_exact_files': ['File:Sankore Mosque in Timbuktu.jpg', 'File:Sankore Madrasah.jpg'],
              'wikimedia_queries': ['Sankore mosque Timbuktu', 'Sankore Madrasah', 'Timbuktu mosque mud']},
             {'scene_num': 3,
              'shot_type': 'لقطة تاريخية لجامع سنكري (Historical Engraving Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'تجدد في عهد مالي، ثم في عهد سنغاي بعدها.',
              'caption_chunks': ['تجدد في عهد مالي', 'ثم في عهد سنغاي', 'وبلغ أوجه!'],
              'wikimedia_exact_files': ['File:Dubois 1896 p279 Timbuktu Sankore Mosque.jpg',
                                        'File:Tombouctou-La mosquée de Sankore (AOF).jpg'],
              'wikimedia_queries': ['Dubois 1896 Timbuktu Sankore',
                                    'Timbuktu Sankore old photograph',
                                    'Mali empire Timbuktu']},
             {'scene_num': 4,
              'shot_type': 'لقطة معمارية لأقواس الجامع (Architecture Detail Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'لكنها لم تكن جامعة مركزية، بل حلقات لعلماء لكل منهم طلابه.',
              'caption_chunks': ['لكنها لم تكن جامعة مركزية', 'بل حلقات لعلماء', 'لكل منهم طلابه!'],
              'wikimedia_exact_files': ['File:Sankore Madrasah.jpg', 'File:Djinguereber Mosque, Timbuktu.jpg'],
              'wikimedia_queries': ['Sankore Madrasah courtyard',
                                    'Djinguereber mosque Timbuktu',
                                    'Timbuktu mosque architecture']},
             {'scene_num': 5,
              'shot_type': 'لقطة قريبة لصفحة مخطوطة مكتوبة بخط اليد (Handwritten Page Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'كان الطلاب ينسخون المخطوطات بأيديهم ليكسبوا رزقهم من الورق.',
              'caption_chunks': ['كان الطلاب ينسخون المخطوطات', 'بأيديهم', 'ليكسبوا رزقهم!'],
              'wikimedia_exact_files': ['File:Timbuktu-139070.jpg', 'File:Timbuktu Manuscript (48522180467).jpg'],
              'wikimedia_queries': ['Timbuktu manuscript page',
                                    'Timbuktu manuscripts collection',
                                    'Arabic manuscript copy']},
             {'scene_num': 6,
              'shot_type': 'لقطة لرفوف مخطوطات (Manuscript Shelves Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'وجمع بعض العلماء مكتبات خاصة تجاوزت ألفاً وستمئة مخطوط.',
              'caption_chunks': ['وجمع بعض العلماء', 'مكتبات خاصة تجاوزت', '١٦٠٠ مخطوط!'],
              'wikimedia_exact_files': ['File:Timbuktu-139073.jpg', 'File:Timbuktu-manuscripts-astronomy-tables.jpg'],
              'wikimedia_queries': ['Timbuktu library manuscripts',
                                    'Timbuktu astronomy tables manuscript',
                                    'private manuscript library']},
             {'scene_num': 7,
              'shot_type': 'لقطة قريبة لصفحة فلكية بجداول (Astronomy Tables Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'فيها الفلك والرياضيات والطب والفقه والتاريخ، علوم كاملة بحروف عربية.',
              'caption_chunks': ['فيها الفلك والرياضيات', 'والطب والفقه والتاريخ', 'علوم كاملة بحروف عربية!'],
              'wikimedia_exact_files': ['File:Timbuktu-manuscripts-astronomy-mathematics.jpg',
                                        'File:Timbuktu-139076.jpg'],
              'wikimedia_queries': ['Timbuktu manuscript astronomy mathematics',
                                    'Timbuktu manuscripts science',
                                    'Arabic astronomy table']},
             {'scene_num': 8,
              'shot_type': 'لقطة واسعة لجامع جنقريبر (Wide Mosque Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ووصف الحسن الوزان رواج سوق الكتب في تمبكتو قبل خمسة قرون.',
              'caption_chunks': ['ووصف الحسن الوزان', 'رواج سوق الكتب في تمبكتو', 'قبل خمسة قرون!'],
              'wikimedia_exact_files': ['File:Fortier 372 Timbuktu Djingereber Mosque.jpg',
                                        'File:Timbuktu-139070.jpg'],
              'wikimedia_queries': ['Djinguereber mosque old photograph',
                                    'Leo Africanus Timbuktu',
                                    'Timbuktu book trade']},
             {'scene_num': 9,
              'shot_type': 'لقطة قريبة لحبر ومحبرة (Ink and Reed Pen Shot)',
              'is_night_scene': False,
              'arabic_sentence': 'ثم جاءت معركة تونديبي سنة ألف وخمسمئة وواحد وتسعين، فتراجعت المدينة.',
              'caption_chunks': ['ثم معركة تونديبي ١٥٩١ م', 'فتراجعت المدينة', 'وخفت نور العلم!'],
              'wikimedia_exact_files': ['File:Timbuktu Ink.jpg', 'File:Dubois 1896 p279 Timbuktu Sankore Mosque.jpg'],
              'wikimedia_queries': ['Timbuktu ink manuscript', 'Battle of Tondibi', 'Songhai empire Timbuktu']},
             {'scene_num': 10,
              'shot_type': 'لقطة ختامية لصفحات مخطوطة محفوظة (Finale Manuscript Pages)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن مئات آلاف المخطوطات بقيت شاهدة على تلك المدينة! اشترك الآن.',
              'caption_chunks': ['لكن مئات آلاف المخطوطات',
                                 'بقيت شاهدة على تلك المدينة!',
                                 'اشترك الآن لمزيد من التاريخ الموثق!'],
              'wikimedia_exact_files': ['File:Timbuktu Manuscript (48522180467).jpg',
                                        'File:Timbuktu-manuscripts-astronomy-tables.jpg'],
              'wikimedia_queries': ['Timbuktu manuscripts preserved',
                                    'Timbuktu manuscript collection',
                                    'Timbuktu Arabic manuscripts']}]},
 {'topic_id': 'chinguetti_desert_manuscript_libraries',
  'legacy_id': 'chinguetti_manuscripts',
  'title': 'شنقيط: مدينة المكتبات التي حمت آلاف المخطوطات في قلب الصحراء! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'قيام مكتبات المخطوطات العائلية في مدينة شنقيط الصحراوية وتراث المحاظر',
                          'historical_period': 'من القرن السابع الهجري / الثالث عشر الميلادي حتى اليوم',
                          'key_figures': ['أسر شنقيط العلمية التي ورثت المكتبات جيلاً بعد جيل',
                                          'علماء المحاظر في الفلك والرياضيات والفقه'],
                          'verified_facts': ['تأسست شنقيط في القرن الثالث عشر الميلادي كمركز لطرق التجارة العابرة '
                                             'للصحراء، وسجلتها اليونسكو تراثاً عالمياً سنة 1996 مع وادان وتيشيت '
                                             'وولاتة.',
                                             'تضم المدينة خمس مكتبات مخطوطات مهمة في النصوص العلمية والقرآنية، كثير '
                                             'منها من العصور الوسطى المتأخرة، وكانت مدارسها تدرّس البلاغة والفقه '
                                             'والفلك والرياضيات والطب.',
                                             'كانت شنقيط محطة رئيسية لحجاج المغرب، وعُرفت موريتانيا كلها في العالم '
                                             'العربي باسم بلاد شنقيط، والمدينة مهددة اليوم بزحف الرمال على بيوتها.'],
                          'historiographical_notes': 'وصف الجغرافيون والرحالة العرب بلاد شنقيط ومدارسها، ثم وثّق '
                                                     'مشروع اليونسكو للتراث المهدد بالخطر مكتباتها الصحراوية وأسرها.',
                          'primary_and_secondary_sources': ['UNESCO: Ancient Ksour of Ouadane, Chinguetti, Tichitt '
                                                            'and Oualata (World Heritage List, 1996, ref. 750).',
                                                            'UNESCO Heritage Emergency Fund: Desert Libraries of '
                                                            'Mauritania.',
                                                            "BBC: 'Inside the abandoned city of ancient libraries' "
                                                            '(2020).'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية أصلية لمدينة شنقيط ومكتباتها '
                                               'ومخطوطاتها من ويكيميديا كومنز تحت الملكية العامة أو رخصة المشاع '
                                               'الإبداعي.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة عامة لمدينة شنقيط القديمة وسط الرمال (Old Town Chinguetti Panorama)',
              'is_night_scene': False,
              'arabic_sentence': 'في قلب الصحراء الموريتانية، مدينة صغيرة تخفي آلاف المخطوطات النادرة.',
              'caption_chunks': ['في قلب الصحراء الموريتانية', 'مدينة صغيرة تخفي', 'آلاف المخطوطات النادرة!'],
              'wikimedia_exact_files': ['File:Chinguetti-Vue Goblale Vieille ville.jpg'],
              'wikimedia_queries': ['Chinguetti old town', 'Chinguetti panorama']},
             {'scene_num': 2,
              'shot_type': 'لقطة لطريق صحراوي ورمال هضبة أدرار حول شنقيط (Sahara Road Adrar)',
              'is_night_scene': False,
              'arabic_sentence': 'شنقيط اتأسست في القرن الثالث عشر كمحطة لقوافل التجارة الصحراوية.',
              'caption_chunks': ['شنقيط اتأسست في القرن الثالث عشر', 'كمحطة لقوافل', 'التجارة الصحراوية'],
              'wikimedia_exact_files': ['File:Chinguetti desert 2007.jpg'],
              'wikimedia_queries': ['Chinguetti desert', 'Adrar plateau Mauritania']},
             {'scene_num': 3,
              'shot_type': 'لقطة لقافلة جمال في الصحراء الموريتانية (Camel Caravan Sahara)',
              'is_night_scene': False,
              'arabic_sentence': 'وكانت محطة للحجاج المغاربة، ومدرسة جمعت علماء الفلك والرياضيات والطب.',
              'caption_chunks': ['وكانت محطة للحجاج المغاربة', 'ومدرسة جمعت علماء', 'الفلك والرياضيات والطب'],
              'wikimedia_exact_files': ['File:Men with camels at the Moorish Chinguetti.jpg'],
              'wikimedia_queries': ['camel caravan Mauritania', 'pilgrims caravan Sahara']},
             {'scene_num': 4,
              'shot_type': 'لقطة لداخل مكتبة قرآنية تقليدية بشنقيط (Inside a Quranic Library)',
              'is_night_scene': False,
              'arabic_sentence': 'المكتبات جوه بيوت عائلات، ورثتها جيل ورا جيل.',
              'caption_chunks': ['المكتبات جوه بيوت عائلات', 'ورثتها جيل', 'ورا جيل'],
              'wikimedia_exact_files': ['File:Chinguetti-biblio.jpg'],
              'wikimedia_queries': ['Chinguetti library interior', 'Quranic library Mauritania']},
             {'scene_num': 5,
              'shot_type': 'لقطة لمخطوطات فلكية عربية مفتوحة (Arabic Astronomy Manuscripts)',
              'is_night_scene': False,
              'arabic_sentence': 'فيها مخطوطات في الفلك والحساب والفقه والشعر، بعضها من القرون الوسطى.',
              'caption_chunks': ['فيها مخطوطات في الفلك والحساب', 'والفقه والشعر', 'بعضها من القرون الوسطى'],
              'wikimedia_exact_files': ['File:Astronomy manuscripts of Chinguetti, Mauritania (31815650887).jpg'],
              'wikimedia_queries': ['Chinguetti astronomy manuscript', 'Arabic astronomy manuscript']},
             {'scene_num': 6,
              'shot_type': 'لقطة لمصحف مخطوط قديم مفتوح على صفحتين (Old Quran Manuscript Pages)',
              'is_night_scene': False,
              'arabic_sentence': 'كل نسخة كانت تتكتب باليد، والورق جاي من مصر والأندلس.',
              'caption_chunks': ['كل نسخة كانت تتكتب باليد', 'والورق جاي من مصر', 'والأندلس'],
              'wikimedia_exact_files': ['File:Quran in Chinguetti.jpg'],
              'wikimedia_queries': ['Chinguetti Quran manuscript', 'handwritten Quran pages']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمخطوط أكلته الأرضة والنمل الأبيض (Termite-Damaged Manuscript)',
              'is_night_scene': False,
              'arabic_sentence': 'لكن الصحراء عدو قديم: الرمل والنمل الأبيض بياكلوا الورق قرون.',
              'caption_chunks': ['لكن الصحراء عدو قديم', 'الرمل والنمل الأبيض', 'بياكلوا الورق قرون'],
              'wikimedia_exact_files': ['File:Chinguetti-Manuscrit-Termites.jpg'],
              'wikimedia_queries': ['termite damaged manuscript Chinguetti', 'Chinguetti manuscript damage']},
             {'scene_num': 8,
              'shot_type': 'لقطة لبيوت غطتها الرمال في المدينة القديمة (Sand-Engulfed Houses)',
              'is_night_scene': False,
              'arabic_sentence': 'الرمال زحفت على المدينة، وأغلب البيوت القديمة اتهجرت أو اندفنت.',
              'caption_chunks': ['الرمال زحفت على المدينة', 'وأغلب البيوت القديمة', 'اتهجرت أو اندفنت'],
              'wikimedia_exact_files': ['File:Chinguetti-Ensablement.JPG'],
              'wikimedia_queries': ['Chinguetti sand encroachment', 'Chinguetti abandoned houses']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمئذنة المسجد العتيق بشنقيط (Friday Mosque Minaret)',
              'is_night_scene': False,
              'arabic_sentence': 'اليونسكو سجلت المدينة كتراث عالمي سنة ألف وتسعمية وستة وتسعين.',
              'caption_chunks': ['اليونسكو سجلت المدينة', 'كتراث عالمي سنة', 'ألف وتسعمية وستة وتسعين'],
              'wikimedia_exact_files': ['File:Photo View of the minaret of the Chinguetti mosque 1965 - Touring Club '
                                        'Italiano BBC 09.jpg'],
              'wikimedia_queries': ['Chinguetti Friday mosque minaret', 'Chinguetti mosque ostrich eggs']},
             {'scene_num': 10,
              'shot_type': 'لقطة لمصحف عمره قرون في مكتبة شنقيط (Nine-Century-Old Quran)',
              'is_night_scene': False,
              'arabic_sentence': 'كتبوا العلم في الصحراء قبل المطابع بقرون، وما زال في بيوتهم.',
              'caption_chunks': ['كتبوا العلم في الصحراء', 'قبل المطابع بقرون', 'وما زال في بيوتهم'],
              'wikimedia_exact_files': ['File:A nine-century-old Koran in the Mauritanian library of Chinguetti.jpg'],
              'wikimedia_queries': ['old Koran Chinguetti library', 'ancient Quran Mauritania']}]},
 {'topic_id': 'rawda_nilometer_nile_flood',
  'legacy_id': 'rawda_nilometer',
  'title': 'مقياس النيل بالروضة: البئر الذي كان يحدد محصول مصر وضرائبها ألف عام! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء مقياس النيل في جزيرة الروضة ووظيفته في قياس فيضان النيل وتقدير الخراج',
                          'historical_period': 'القرن الثالث الهجري / التاسع الميلادي (عهد الخليفة العباسي المتوكل) '
                                               'حتى العصر الحديث',
                          'key_figures': ['الخليفة العباسي المتوكل على الله', 'أحمد بن محمد الحاسب (مهندس المقياس)'],
                          'verified_facts': ['أمر الخليفة العباسي المتوكل ببناء المقياس الحالي في جزيرة الروضة سنة '
                                             '861 ميلادية، وصممه الفلكي أحمد بن محمد الحاسب.',
                                             'المقياس بئر عميق ينزل إليه سلم، وفي وسطه عمود رخامي مدرّج بوحدة الذراع '
                                             'لقياس ارتفاع مياه الفيضان.',
                                             'كان بلوغ الفيضان ستة عشر ذراعاً يُعلن وفاء النيل، وعلى الرقم المبني '
                                             'عليه كان يُقدّر الخراج والضرائب على زراعة مصر.',
                                             'ظل المقياس مستخدماً لقرون طويلة، وزاره الرحالة الأوروبيون وكتبوا عنه '
                                             'في مؤلفاتهم.'],
                          'historiographical_notes': 'وصفه المؤرخون المصريون كالمقريزي وابن دقماق، ورسمه الأوروبيون '
                                                     'في كتب القرن السابع عشر، وبقيت أرقام الفيضان المسجلة عنده مادة '
                                                     'أساسية لتاريخ المناخ والاقتصاد في مصر.',
                          'primary_and_secondary_sources': ['المقريزي: المواعظ والاعتبار بذكر الخطط والآثار (الخطط '
                                                            'المقريزية).',
                                                            'Athanasius Kircher: Oedipus Aegyptiacus (1652-1654), '
                                                            'Nilometer plate.',
                                                            'UNESCO World Heritage Centre: Rawda Island Nilometer '
                                                            '(Historic Cairo).'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية أصلية للمقياس بجزيرة الروضة ومطبوعات '
                                               'تاريخية عنه من ويكيميديا كومنز تحت الملكية العامة أو رخصة المشاع '
                                               'الإبداعي.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لمدخل مقياس النيل بجزيرة الروضة (Nilometer Entrance Rawda)',
              'is_night_scene': False,
              'arabic_sentence': 'في قلب القاهرة، بئر عميق كان بيقرر مصير مصر كل سنة.',
              'caption_chunks': ['في قلب القاهرة', 'بئر عميق كان بيقرر', 'مصير مصر كل سنة!'],
              'wikimedia_exact_files': ['File:Nilometer at Rawda Island, World Heritage Day, Cairo 01.jpg'],
              'wikimedia_queries': ['Nilometer Rawda Island', 'Nilometer Cairo entrance']},
             {'scene_num': 2,
              'shot_type': 'لقطة تاريخية لمقياس النيل سنة 1966 (Nilometer 1966 Photo)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمه مقياس النيل، في جزيرة الروضة من أكتر من ألف سنة.',
              'caption_chunks': ['اسمه مقياس النيل', 'في جزيرة الروضة', 'من أكتر من ألف سنة'],
              'wikimedia_exact_files': ['File:Nilometer Rhoda Island Cairo June 1966.jpg'],
              'wikimedia_queries': ['Nilometer Rhoda Island historic photo', 'Nilometer Cairo 1960s']},
             {'scene_num': 3,
              'shot_type': 'لقطة لجدران المقياس الحجرية من الداخل (Nilometer Stone Walls)',
              'is_night_scene': False,
              'arabic_sentence': 'الخليفة المتوكل أمر ببنائه سنة إحدى وستين وثمانمية ميلادية.',
              'caption_chunks': ['الخليفة المتوكل أمر ببنائه', 'سنة إحدى وستين', 'وثمانمية ميلادية'],
              'wikimedia_exact_files': ['File:Nilometer at Rawda Island, World Heritage Day, Cairo 03.jpg'],
              'wikimedia_queries': ['Nilometer al-Mutawakkil', 'Nilometer interior Cairo']},
             {'scene_num': 4,
              'shot_type': 'لقطة للبئر العميق والعمود الرخامي (Nilometer Shaft and Column)',
              'is_night_scene': False,
              'arabic_sentence': 'المقياس عمود رخام في بئر، عليه علامات بتقيس ارتفاع المية.',
              'caption_chunks': ['المقياس عمود رخام في بئر', 'عليه علامات', 'بتقيس ارتفاع المية'],
              'wikimedia_exact_files': ['File:Kairo Nilometer BW 1.jpg'],
              'wikimedia_queries': ['Nilometer shaft column', 'Nilometer measuring column Cairo']},
             {'scene_num': 5,
              'shot_type': 'لقطة لعلامات القياس المحفورة على العمود (Cubit Marks on Column)',
              'is_night_scene': False,
              'arabic_sentence': 'لو الفيضان وصل ستاشر ذراع، كان معناه وفاء النيل.',
              'caption_chunks': ['لو الفيضان وصل ستاشر ذراع', 'كان معناه', 'وفاء النيل'],
              'wikimedia_exact_files': ['File:Cairo Roda Nilometer panorama.jpg'],
              'wikimedia_queries': ['Nilometer scale marks', 'cubit marks nilometer']},
             {'scene_num': 6,
              'shot_type': 'لقطة لسلم المقياس الهابط نحو الماء (Nilometer Stairs)',
              'is_night_scene': False,
              'arabic_sentence': 'والرقم ده كان بيحدد الخراج والضرايب على الفلاحين في كل مصر.',
              'caption_chunks': ['والرقم ده كان بيحدد الخراج', 'والضرايب على الفلاحين', 'في كل مصر'],
              'wikimedia_exact_files': ['File:Nilometer at Rawda Island, World Heritage Day, Cairo 07.jpg'],
              'wikimedia_queries': ['Nilometer stairs', 'Nilometer well Cairo']},
             {'scene_num': 7,
              'shot_type': 'لقطة لزوايا المقياس الحجرية والفتحات العلوية (Nilometer Upper Openings)',
              'is_night_scene': False,
              'arabic_sentence': 'فلكيين وحاسبين كانوا بيراقبوا المقياس كل يوم في موسم الفيضان.',
              'caption_chunks': ['فلكيين وحاسبين', 'كانوا بيراقبوا المقياس كل يوم', 'في موسم الفيضان'],
              'wikimedia_exact_files': ['File:Gezicht op een nilometer te Caïro Nilometer at Cairo (titel op object), RP-F-2001-7-1171-1.jpg'],
              'wikimedia_queries': ['Nilometer astronomy Cairo', 'Nilometer observation']},
             {'scene_num': 8,
              'shot_type': 'لقطة لجدار المقياس ونقوشه القديمة (Nilometer Carved Wall)',
              'is_night_scene': False,
              'arabic_sentence': 'المقياس فضل شغال أكتر من ألف سنة، لحد قريب جداً.',
              'caption_chunks': ['المقياس فضل شغال', 'أكتر من ألف سنة', 'لحد قريب جداً'],
              'wikimedia_exact_files': ['File:Nilometer at Rawda Island, World Heritage Day, Cairo 04.jpg'],
              'wikimedia_queries': ['Nilometer old wall Cairo', 'Nilometer history']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمطبوع أوروبي قديم يرسم مقياس النيل (Kircher Nilometer Engraving)',
              'is_night_scene': False,
              'arabic_sentence': 'الرحالة الأوروبيين كانوا بيجوا يتفرجوا عليه ويكتبوا عنه في كتبهم.',
              'caption_chunks': ['الرحالة الأوروبيين كانوا بيجوا', 'يتفرجوا عليه ويكتبوا عنه', 'في كتبهم'],
              'wikimedia_exact_files': ['File:Kircher oedipus aegyptiacus 5 nilometer.png'],
              'wikimedia_queries': ['Kircher Nilometer engraving', 'Nilometer 17th century print']},
             {'scene_num': 10,
              'shot_type': 'لقطة داخلية للمقياس من أعلى (Nilometer Interior From Above)',
              'is_night_scene': False,
              'arabic_sentence': 'بئر صغير في القاهرة، كان بيحكم اقتصاد دولة كاملة كل سنة.',
              'caption_chunks': ['بئر صغير في القاهرة', 'كان بيحكم اقتصاد', 'دولة كاملة كل سنة'],
              'wikimedia_exact_files': ['File:Nilometer. Roda Innen.JPG'],
              'wikimedia_queries': ['Nilometer interior Roda', 'Nilometer Cairo inside']}]},
 {'topic_id': 'qazwini_wonders_of_creation',
  'legacy_id': 'qazwini_ajaib',
  'title': 'القزويني: العالم الذي كتب موسوعة عن كل مخلوق في الكون قبل سبعة قرون! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'تأليف كتاب عجائب المخلوقات وغرائب الموجودات للقاضي زكريا القزويني',
                          'historical_period': 'القرن السابع الهجري / الثالث عشر الميلادي (العصر العباسي المتأخر)',
                          'key_figures': ['زكريا بن محمد بن محمود القزويني (ت. 682 هـ / 1283 م)'],
                          'verified_facts': ['زكريا القزويني عالم وقاضٍ وفلكي فارسي الأصل، عاش في بغداد وواسط، وتوفي '
                                             'سنة 1283 ميلادية.',
                                             'ألّف كتاب عجائب المخلوقات وغرائب الموجودات بالعربية، وقسّمه إلى قسم '
                                             'سماوي عن الأفلاك والملائكة والنجوم، وقسم أرضي عن المعادن والنبات '
                                             'والحيوان والمخلوقات العجيبة.',
                                             'انتشرت نسخ الكتاب المزودة برسومات ملونة في فارس والعراق والأناضول، '
                                             'ومنها نسخة مؤرخة سنة 1322 محفوظة في مكتبة السليمانية بإسطنبول.',
                                             'كتب القزويني أيضاً كتاب آثار البلاد وأخبار العباد في الجغرافيا والأمم، '
                                             'ونسخ الكتاب محفوظة اليوم في متاحف ومكتبات العالم.'],
                          'historiographical_notes': 'الكتاب جمع بين العلم الوصفي والأسطورة كما كانت تصورها ثقافة '
                                                     'عصره، ورسوماته أرشيف بصري لتاريخ تصور الإنسان للحيوان والكون، '
                                                     'لا مرجعاً علمياً حديثاً.',
                          'primary_and_secondary_sources': ['زكريا القزويني: عجائب المخلوقات وغرائب الموجودات '
                                                            '(مخطوطات Süleymaniye, Yeni Cami 813؛ Walters W.659).',
                                                            'زكريا القزويني: آثار البلاد وأخبار العباد.',
                                                            'The Metropolitan Museum of Art / Walters Art Museum '
                                                            'catalogues of Islamic manuscript folios.'],
                          'visual_disclosure': 'المشاهد تعرض صفحات أصلية مصورة من مخطوطات عجائب المخلوقات المحفوظة '
                                               'في متاحف العالم، من ويكيميديا كومنز تحت الملكية العامة أو رخصة '
                                               'المشاع الإبداعي.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لغلاف مخطوط عجائب المخلوقات للقزويني (Ajaib al-Makhluqat Title Page)',
              'is_night_scene': False,
              'arabic_sentence': 'قبل سبعمية سنة، عالم فارسي كتب عن كل مخلوق في الكون.',
              'caption_chunks': ['قبل سبعمية سنة', 'عالم فارسي كتب', 'عن كل مخلوق في الكون!'],
              'wikimedia_exact_files': ["File:Aja'ib al-Makhluqat by Zakariya al-Qazwini.png"],
              'wikimedia_queries': ['Ajaib al-Makhluqat Qazwini', 'Qazwini book page']},
             {'scene_num': 2,
              'shot_type': 'لقطة لبلاط الخليفة العباسي في بغداد من مخطوطة مصورة (Abbasid Caliph Court Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمه القزويني، اشتغل قاضي وعالم فلك في بغداد وواسط.',
              'caption_chunks': ['اسمه القزويني', 'اشتغل قاضي وعالم فلك', 'في بغداد وواسط'],
              'wikimedia_exact_files': ['File:In the Palace of the ‘Abbasid Caliph. Folio from a manuscript of '
                                        'Nigaristan, Iran, probably Shiraz, dated 1573-74.jpg'],
              'wikimedia_queries': ['Abbasid Baghdad court miniature', 'Qazwini Baghdad']},
             {'scene_num': 3,
              'shot_type': 'لقطة لصفحة عنوان مخطوط القزويني الفارسية 1322 (Qazwini Frontispiece 1322)',
              'is_night_scene': False,
              'arabic_sentence': 'كتابه عجائب المخلوقات وغرائب الموجودات، جمع فيه السماوات والأرض.',
              'caption_chunks': ['كتابه عجائب المخلوقات', 'وغرائب الموجودات', 'جمع فيه السماوات والأرض'],
              'wikimedia_exact_files': ['File:Frontispiece. Qazwīnī, Ajāxib al-makhlūqāt wa-gharāxib al-mawjūdāt. '
                                        'Fars, 722 (1322). Istanbul, Süleymaniye Library, Yeni Cami 813, fols. '
                                        '1v–2r.jpg'],
              'wikimedia_queries': ['Qazwini frontispiece manuscript', 'Ajaib al-Makhluqat illuminated page']},
             {'scene_num': 4,
              'shot_type': 'لقطة لرسم الملك إسرافيل من مخطوط القزويني (Angel Israfil Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'الجزء الأول عن الأفلاك والنجوم والملائكة، زي الملك إسرافيل.',
              'caption_chunks': ['الجزء الأول عن الأفلاك', 'والنجوم والملائكة', 'زي الملك إسرافيل'],
              'wikimedia_exact_files': ["File:Angel Israfil, from Aja'ib al-makhluqat wa ghara'ib al-mawjudat (The "
                                        'Wonders of Creations and Oddities of Existence) by al-Qazvini, Iraq or '
                                        'Turkey, early 1400s, ink, color - Freer Gallery of Art - DSC04720.jpg'],
              'wikimedia_queries': ['Qazwini Angel Israfil', 'Islamic angel miniature Qazwini']},
             {'scene_num': 5,
              'shot_type': 'لقطة لرسم أسد من صفحات القزويني (Qazwini Lion Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'والجزء التاني عن المعادن والنباتات والحيوانات اللي كانت معروفة وقتها.',
              'caption_chunks': ['والجزء التاني عن المعادن', 'والنباتات والحيوانات', 'اللي كانت معروفة وقتها'],
              'wikimedia_exact_files': ['File:Zakariya ibn Muhammad Qazwini - A Lion - Walters W65980A - Full '
                                        'Page.jpg'],
              'wikimedia_queries': ['Qazwini lion Walters', 'Qazwini animal folio']},
             {'scene_num': 6,
              'shot_type': 'لقطة لرسم تنين من مخطوط القزويني (Qazwini Dragon Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'وجزء تالت عن المخلوقات العجيبة، زي السمكة اللي شايلة الأرض.',
              'caption_chunks': ['وجزء تالت عن المخلوقات العجيبة', 'زي السمكة', 'اللي شايلة الأرض'],
              'wikimedia_exact_files': ["File:Muhammad ibn Muhammad Shakir Ruzmah-'i Nathani - A Dragon - Walters "
                                        'W659175A - Full Page.jpg'],
              'wikimedia_queries': ['Qazwini dragon miniature', 'Ajaib al-Makhluqat dragon']},
             {'scene_num': 7,
              'shot_type': 'لقطة لصفحة مصورة بحصان ملون من القزويني (Qazwini Horse Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'النسخ المخطوطة من الكتاب فيها رسومات ملونة، بقت تحف فنية.',
              'caption_chunks': ['النسخ المخطوطة من الكتاب', 'فيها رسومات ملونة', 'بقت تحف فنية'],
              'wikimedia_exact_files': ['File:Zakariya ibn Muhammad Qazwini - A Horse - Walters W65976B - Full '
                                        'Page.jpg'],
              'wikimedia_queries': ['Qazwini horse Walters', 'illustrated Qazwini manuscript page']},
             {'scene_num': 8,
              'shot_type': 'لقطة لبلاطة خزفية عليها رسم من عالم القزويني (Qazwini Louvre Tile)',
              'is_night_scene': False,
              'arabic_sentence': 'الكتاب اترجم وانتشر، ونسخه موجودة لحد النهاردة في متاحف العالم.',
              'caption_chunks': ['الكتاب اترجم وانتشر', 'ونسخه موجودة لحد النهاردة', 'في متاحف العالم'],
              'wikimedia_exact_files': ['File:Tile al-Qazwini Louvre MAO1194.jpg'],
              'wikimedia_queries': ['Qazwini Louvre tile', 'Ajaib al-Makhluqat ceramic']},
             {'scene_num': 9,
              'shot_type': 'لقطة لرسم وحيد القرن في مخطوط القزويني (Qazwini Rhinoceros Folio)',
              'is_night_scene': False,
              'arabic_sentence': 'ووصف حيوانات حقيقية من روايات الرحالة، زي وحيد القرن.',
              'caption_chunks': ['ووصف حيوانات حقيقية', 'من روايات الرحالة', 'زي وحيد القرن'],
              'wikimedia_exact_files': ['File:Zakariya ibn Muhammad Qazwini - A Rhinoceros - Walters W659112A - Full '
                                        'Page.jpg'],
              'wikimedia_queries': ['Qazwini rhinoceros', 'Arabic manuscript rhinoceros']},
             {'scene_num': 10,
              'shot_type': 'لقطة لمخلوق خرافي ذي قرن واحد من القزويني (Qazwini One-Horned Creature)',
              'is_night_scene': False,
              'arabic_sentence': 'كتاب واحد حفظ نظرة عالم مسلم للكون قبل ما يظهر التلسكوب.',
              'caption_chunks': ['كتاب واحد حفظ', 'نظرة عالم مسلم للكون', 'قبل ما يظهر التلسكوب'],
              'wikimedia_exact_files': ['File:Zakariya ibn Muhammad Qazwini - An Animal with One Horn Aras - Walters '
                                        'W659106A - Full Page.jpg'],
              'wikimedia_queries': ['Qazwini one horned animal', 'Ajaib al-Makhluqat creature']}]},
 {'topic_id': 'qalawun_bimaristan_cairo',
  'legacy_id': 'qalawun_bimaristan',
  'title': 'البيمارستان المنصوري: المستشفى الذي عالج القاهرة مجاناً سبعة قرون! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء البيمارستان المنصوري (مستشفى قلاوون) في القاهرة المملوكية ووقفه على '
                                        'علاج الناس مجاناً',
                          'historical_period': 'القرن السابع الهجري / الثالث عشر الميلادي (عهد السلطان المنصور '
                                               'قلاوون)',
                          'key_figures': ['السلطان المملوكي المنصور سيف الدين قلاوون (ت. 689 هـ / 1290 م)',
                                          'أطباء البيمارستان وأساتذة الطب في القاهرة'],
                          'verified_facts': ['بنى السلطان المنصور قلاوون البيمارستان سنة 1284-1285 ميلادية ضمن مجمع '
                                             'يضم ضريحه ومدرسة، في شارع بين القصرين بوسط القاهرة.',
                                             'أوقف قلاوون على البيمارستان أوقافاً دائمة تصرف على العلاج والدواء '
                                             'وإطعام المرضى، فكان العلاج فيه مجانياً بلا مقابل.',
                                             'ضم البيمارستان أقساماً منفصلة للرجال والنساء، وعناية بأمراض العيون '
                                             'والجراحة والحميات، وصيدلية ومكتبة، وكان فيه تدريب للطلبة على يد أطباء '
                                             'القصر.',
                                             'ظل البيمارستان يؤدي دوره قروناً طويلة بعد وفاة مؤسسه، وتذكر المصادر '
                                             'أنه عمل حتى مطلع القرن العشرين الميلادي.'],
                          'historiographical_notes': 'وصفه المؤرخون المصريون كالمقريزي وابن إياس في أخبار القاهرة، '
                                                     'وأوقافه ووثائقه محفوظة ضمن سجلات الأوقاف المملوكية، وتُروى عنه '
                                                     'حكايات شعبية تُنسب إلى يوم افتتاحه.',
                          'primary_and_secondary_sources': ['المقريزي: المواعظ والاعتبار بذكر الخطط والآثار (خطط '
                                                            'القاهرة).',
                                                            'ابن إياس: بدائع الزهور في وقائع الدهور.',
                                                            'Doris Behrens-Abouseif: Islamic Architecture in Cairo: '
                                                            'An Introduction.',
                                                            'Ahmad Isa Bey: تاريخ البيمارستانات في الإسلام.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية أصلية لمجمع السلطان قلاوون وشارع المعز '
                                               'بالقاهرة من ويكيميديا كومنز تحت رخصة المشاع الإبداعي.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لواجهة مستشفى قلاوون للعيون بالحجر المملوكي (Qalawun Eye Hospital Facade)',
              'is_night_scene': False,
              'arabic_sentence': 'في القاهرة المملوكية، مستشفى كان بيعالج الناس ببلاش، من غير فلوس.',
              'caption_chunks': ['في القاهرة المملوكية', 'مستشفى كان بيعالج الناس ببلاش', 'من غير فلوس!'],
              'wikimedia_exact_files': ['File:Qalawun complex 01 - Qalawoun Eye Hospital.jpg'],
              'wikimedia_queries': ['Qalawun complex eye hospital', 'Bimaristan Qalawun Cairo']},
             {'scene_num': 2,
              'shot_type': 'لقطة لمدخل المجمع وبوابته المزخرفة (Qalawun Complex Entrance)',
              'is_night_scene': False,
              'arabic_sentence': 'السلطان المنصور قلاوون بناه سنة ألف وميتين وأربعة وتمانين ميلادية.',
              'caption_chunks': ['السلطان المنصور قلاوون بناه', 'سنة ألف وميتين', 'وأربعة وتمانين ميلادية'],
              'wikimedia_exact_files': ['File:Qalawun complex 0002.jpg'],
              'wikimedia_queries': ['Qalawun complex entrance', 'Sultan Qalawun building Cairo']},
             {'scene_num': 3,
              'shot_type': 'لقطة لقبة الضريح والمدرسة الملحقة بالمستشفى (Qalawun Mausoleum and Madrasa)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمه البيمارستان المنصوري، وفي نفس المكان ضريح السلطان ومدرسة.',
              'caption_chunks': ['اسمه البيمارستان المنصوري', 'وفي نفس المكان', 'ضريح السلطان ومدرسة'],
              'wikimedia_exact_files': ['File:Qalawun complex 0003.jpg'],
              'wikimedia_queries': ['Qalawun mausoleum Cairo', 'Qalawun madrasa complex']},
             {'scene_num': 4,
              'shot_type': 'لقطة للصحن الداخلي والممرات الحجرية (Qalawun Courtyard Corridors)',
              'is_night_scene': False,
              'arabic_sentence': 'قلاوون وقف عليه أوقاف دائمة، عشان العلاج والدوا يفضل مجاني.',
              'caption_chunks': ['قلاوون وقف عليه أوقاف دائمة', 'عشان العلاج والدوا', 'يفضل مجاني'],
              'wikimedia_exact_files': ['File:Qalawun complex 02.jpg'],
              'wikimedia_queries': ['Qalawun complex courtyard', 'Mamluk hospital waqf']},
             {'scene_num': 5,
              'shot_type': 'لقطة لتفاصيل العمارة المملوكية والنوافذ (Mamluk Architectural Detail)',
              'is_night_scene': False,
              'arabic_sentence': 'جواه أقسام منفصلة للرجالة والستات، وعيادة للعيون والجراحة.',
              'caption_chunks': ['جواه أقسام منفصلة', 'للرجالة والستات', 'وعيادة للعيون والجراحة'],
              'wikimedia_exact_files': ['File:Qalawun complex 07.jpg'],
              'wikimedia_queries': ['Qalawun complex interior', 'Mamluk hospital wards']},
             {'scene_num': 6,
              'shot_type': 'لقطة لرواق طويل بأقواس حجرية (Stone Arches Corridor)',
              'is_night_scene': False,
              'arabic_sentence': 'كان فيه صيدلية ومكتبة، وأطباء بيدرسوا للطلبة جوه المستشفى.',
              'caption_chunks': ['كان فيه صيدلية ومكتبة', 'وأطباء بيدرسوا للطلبة', 'جوه المستشفى'],
              'wikimedia_exact_files': ['File:Qalawun complex 08.jpg'],
              'wikimedia_queries': ['Qalawun corridor arches', 'medieval Islamic hospital pharmacy']},
             {'scene_num': 7,
              'shot_type': 'لقطة لزخارف الجدران والقباب من الداخل (Qalawun Interior Decoration)',
              'is_night_scene': False,
              'arabic_sentence': 'المستشفى فضل شغال قرون طويلة، واتقفل في بداية القرن العشرين.',
              'caption_chunks': ['المستشفى فضل شغال قرون طويلة', 'واتقفل في بداية', 'القرن العشرين'],
              'wikimedia_exact_files': ['File:Qalawun complex 09.jpg'],
              'wikimedia_queries': ['Qalawun complex history', 'Bimaristan centuries']},
             {'scene_num': 8,
              'shot_type': 'لقطة لسقف مزخرف بالمقرنصات (Mamluk Muqarnas Ceiling)',
              'is_night_scene': False,
              'arabic_sentence': 'الرحالة اللي زاروه وصفوا تنظيم المستشفى والرعاية اللي كانت جواه.',
              'caption_chunks': ['الرحالة اللي زاروه', 'وصفوا تنظيم المستشفى', 'والرعاية اللي كانت جواه'],
              'wikimedia_exact_files': ['File:Qalawun complex 12.jpg'],
              'wikimedia_queries': ['Qalawun muqarnas ceiling', 'travelers description bimaristan']},
             {'scene_num': 9,
              'shot_type': 'لقطة شاملة لمجمع قلاوون من الشارع (Qalawun Complex Street View)',
              'is_night_scene': False,
              'arabic_sentence': 'يقال إن قلاوون رفض يدخل المستشفى قبل ما يمتلي مرضى.',
              'caption_chunks': ['يقال إن قلاوون رفض يدخل', 'المستشفى قبل ما', 'يمتلي مرضى'],
              'wikimedia_exact_files': ['File:Qalawun Complex 2019.jpg'],
              'wikimedia_queries': ['Qalawun complex 2019', 'Sultan Qalawun hospital opening story']},
             {'scene_num': 10,
              'shot_type': 'لقطة لشارع المعز وبيوت القاهرة التاريخية (Muizz Street Cairo)',
              'is_night_scene': False,
              'arabic_sentence': 'المبنى لسه واقف في شارع المعز، شاهد على رعاية صحية شاملة.',
              'caption_chunks': ['المبنى لسه واقف في شارع المعز', 'شاهد على', 'رعاية صحية شاملة'],
              'wikimedia_exact_files': ['File:Egypt, Cairo, Muizz Market Street, Islamic Cairo.jpg'],
              'wikimedia_queries': ['Muizz street Cairo', 'Islamic Cairo street']}]},
 {'topic_id': 'battle_of_diu_1509',
  'legacy_id': 'battle_diu',
  'title': 'معركة ديو 1509: كيف كسر البرتغاليون طريق التوابل الذي حماه المماليك؟ #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'معركة ديو البحرية بين الأسطول البرتغالي وتحالف المماليك وجوجارات وكاليكوت',
                          'historical_period': 'مطلع القرن العاشر الهجري / السادس عشر الميلادي (3 فبراير 1509)',
                          'key_figures': ['فرانسيسكو دي ألميدا (نائب ملك البرتغال في الهند)',
                                          'حسين الكردي (قائد أسطول المماليك)',
                                          'ملك أياز (حاكم ديو باسم جوجارات)',
                                          'زامورين كاليكوت'],
                          'verified_facts': ['دارت معركة ديو البحرية في 3 فبراير 1509 قرب ميناء ديو في جوجارات '
                                             'بالهند، بين الأسطول البرتغالي بقيادة فرانسيسكو دي ألميدا وتحالف أساطيل '
                                             'المماليك وجوجارات وكاليكوت بدعم من البندقية.',
                                             'انتصر البرتغاليون بفضل تفوق مدفعية السفن وتنظيمها البحري، وتدمّر معظم '
                                             'الأسطول المصري المملوكي في المعركة.',
                                             'كانت المعركة انتقاماً لمقتل لورينسو بن ألميدا في معركة شاول سنة 1508، '
                                             'ومهّدت لسيطرة البرتغال على طريق التوابل عبر المحيط الهندي.',
                                             'أضعفت الخسارة اقتصاد دولة المماليك ومكانتها، وجاء سقوط الدولة '
                                             'المملوكية على يد العثمانيين بعدها بسنوات قليلة سنة 1517.'],
                          'historiographical_notes': 'تأتي تفاصيل المعركة من مصادر برتغالية معاصرة وشهادات مشاركين، '
                                                     'بينما تُروى من الجانب المملوكي والهندي في مصادر متأخرة، '
                                                     'فاختلفت الأرقام المذكورة للسفن والخسائر بين الروايات.',
                          'primary_and_secondary_sources': ['Gaspar Correia: Lendas da Índia (أسطورة الهند).',
                                                            'Fernão Lopes de Castanheda: História do descobrimento e '
                                                            'conquista da Índia pelos Portugueses.',
                                                            'ابن إياس: بدائع الزهور في وقائع الدهور (لأخبار الدولة '
                                                            'المملوكية).',
                                                            'Michael N. Pearson: The Portuguese in India (The New '
                                                            'Cambridge History of India).'],
                          'visual_disclosure': 'المشاهد تعرض مطبوعات ورسومات تاريخية أصلية عن معركة ديو والسفن '
                                               'البرتغالية، وصوراً فوتوغرافية لقلعة ديو، من ويكيميديا كومنز تحت '
                                               'الملكية العامة أو رخصة المشاع الإبداعي.'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لمطبوع قديم يرسم معركة ديو البحرية (Engraving of the Battle of Diu)',
              'is_night_scene': False,
              'arabic_sentence': 'سنة ألف وخمسمية وتسعة، في المحيط الهندي، حصلت معركة غيرت التجارة.',
              'caption_chunks': ['سنة ألف وخمسمية وتسعة', 'في المحيط الهندي', 'حصلت معركة غيرت التجارة!'],
              'wikimedia_exact_files': ['File:Insigne vitória alcançada pelo Vice-Rei D. Francisco de Almeida contra '
                                        'as armadas do Sultão do Egito, e dos Reis de Cambaia e Calecute.jpg'],
              'wikimedia_queries': ['Battle of Diu engraving', 'Diu 1509 painting']},
             {'scene_num': 2,
              'shot_type': 'لقطة لتوابل وبهارات معروضة في أكوام (Spices Piles)',
              'is_night_scene': False,
              'arabic_sentence': 'البرتغاليين كانوا عايزين يسيطروا على طريق التوابل اللي بيمر بمصر.',
              'caption_chunks': ['البرتغاليين كانوا عايزين', 'يسيطروا على طريق التوابل', 'اللي بيمر بمصر'],
              'wikimedia_exact_files': ['File:Spice! (45645850944).jpg'],
              'wikimedia_queries': ['spice trade pepper', 'Indian spices market']},
             {'scene_num': 3,
              'shot_type': 'لقطة لرسم سفن المعركة في ميناء ديو (Battle of Diu Ships)',
              'is_night_scene': False,
              'arabic_sentence': 'في بحر ديو، قابلوا أسطول المماليك وجوجارات وزامورين كاليكوت.',
              'caption_chunks': ['في بحر ديو', 'قابلوا أسطول المماليك', 'وجوجارات وزامورين كاليكوت'],
              'wikimedia_exact_files': ['File:Batalha de Diu.png'],
              'wikimedia_queries': ['Batalha de Diu', 'Mamluk Gujarat fleet 1509']},
             {'scene_num': 4,
              'shot_type': 'لقطة لصفحة مخطوطة مصورة عن معارك البرتغال في الشرق (Portuguese Chronicles Illumination)',
              'is_night_scene': False,
              'arabic_sentence': 'المماليك كانوا بيحموا طريق التوابل اللي بيمر من البحر الأحمر.',
              'caption_chunks': ['المماليك كانوا بيحموا', 'طريق التوابل اللي بيمر', 'من البحر الأحمر'],
              'wikimedia_exact_files': ['File:History of Abrantes, MIAA 09.jpg'],
              'wikimedia_queries': ['Portuguese chronicle illumination India', 'Mamluk Red Sea spice route']},
             {'scene_num': 5,
              'shot_type': 'لقطة لوحة زيتية لمعركة ديو البحرية (Painting of Diu Naval Battle)',
              'is_night_scene': False,
              'arabic_sentence': 'والبندقية ساعدت المماليك، لأن تجارتها في الشرق اتأثرت بالبرتغاليين.',
              'caption_chunks': ['والبندقية ساعدت المماليك', 'لأن تجارتها في الشرق', 'اتأثرت بالبرتغاليين'],
              'wikimedia_exact_files': ['File:Diu1.jpg'],
              'wikimedia_queries': ['Diu naval battle painting', 'Venice Mamluk alliance spice']},
             {'scene_num': 6,
              'shot_type': 'لقطة لسفن كاراك برتغالية مسلحة بالمدافع (Portuguese Carracks)',
              'is_night_scene': False,
              'arabic_sentence': 'البرتغاليين كانوا أقوى في المدفعية، وده اللي حسم المعركة.',
              'caption_chunks': ['البرتغاليين كانوا أقوى', 'في المدفعية', 'وده اللي حسم المعركة'],
              'wikimedia_exact_files': ['File:Portuguese Carracks off a Rocky Coast.jpg'],
              'wikimedia_queries': ['Portuguese carrack cannons', '16th century Portuguese warship']},
             {'scene_num': 7,
              'shot_type': 'لقطة لصورة فرانسيسكو دي ألميدا في مخطوطة برتغالية (Francisco de Almeida Portrait)',
              'is_night_scene': False,
              'arabic_sentence': 'الأسطول المصري اتدمر تقريباً، وألميدا انتقم لمقتل ابنه لورينسو.',
              'caption_chunks': ['الأسطول المصري اتدمر تقريباً', 'وألميدا انتقم', 'لمقتل ابنه لورينسو'],
              'wikimedia_exact_files': ['File:D. Francisco de Almeida (Livro de Lisuarte de Abreu).jpg'],
              'wikimedia_queries': ['Francisco de Almeida portrait', 'Lourenco de Almeida death Chaul']},
             {'scene_num': 8,
              'shot_type': 'لقطة لرسم قلعة ديو البرتغالية في القرن السادس عشر (Portuguese Fortress of Diu)',
              'is_night_scene': False,
              'arabic_sentence': 'بعد ديو، البرتغال سيطرت على تجارة التوابل في المحيط الهندي.',
              'caption_chunks': ['بعد ديو', 'البرتغال سيطرت على تجارة التوابل', 'في المحيط الهندي'],
              'wikimedia_exact_files': ['File:The Portuguese Fortress of Diu in the mid-16th century.png'],
              'wikimedia_queries': ['Portuguese fortress Diu 16th century', 'Diu fort plan']},
             {'scene_num': 9,
              'shot_type': 'لقطة لرسم قلعة ديو سنة 1539 (Fortress of Diu 1539)',
              'is_night_scene': False,
              'arabic_sentence': 'الخسارة دي ضربت اقتصاد المماليك، وضعفت مكانتهم قبل سقوط دولتهم.',
              'caption_chunks': ['الخسارة دي ضربت اقتصاد المماليك', 'وضعفت مكانتهم', 'قبل سقوط دولتهم'],
              'wikimedia_exact_files': ['File:Fortress of Diu in 1539.jpg'],
              'wikimedia_queries': ['Diu fortress 1539', 'Mamluk decline 1517']},
             {'scene_num': 10,
              'shot_type': 'لقطة لقلعة ديو والفنار على البحر اليوم (Diu Fortress and Lighthouse Today)',
              'is_night_scene': False,
              'arabic_sentence': 'معركة في بحر بعيد، غيّرت خريطة التجارة في العالم كله.',
              'caption_chunks': ['معركة في بحر بعيد', 'غيّرت خريطة التجارة', 'في العالم كله'],
              'wikimedia_exact_files': ['File:Diu Fortress and lighthouse, Aug. 2012.jpg'],
              'wikimedia_queries': ['Diu fortress lighthouse', 'Diu India coast']}]},
{'topic_id': 'timbuktu_sankore_manuscripts',
 'title': 'تمبكتو: مدينة طينية في قلب الصحراء خبّأت مئات آلاف المخطوطات! #مخطوطات_منسية #shorts',
 'historical_metadata': {'event_name': 'ازدهار تمبكتو كمركز تجارة وعلم ومخطوطات في غرب أفريقيا',
                         'historical_period': 'من تأسيسها حوالي 1100 م حتى حفظ مخطوطاتها في العصر الحديث',
                         'key_figures': ['منسا موسى، سلطان مالي (ت. 1337 م)',
                                         'أبو إسحاق الساحلي، معماري جامع جينجيريبر',
                                         'أحمد بابا التمبكتي، فقيه ومؤلف (1556–1627 م)'],
                         'verified_facts': ['تأسست تمبكتو حوالي سنة 1100 ميلادية كمعسكر موسمي على طريق القوافل الصحراوية، ثم صارت سوقاً للملح القادم من تغازة '
                                            'والذهب القادم من الجنوب.',
                                            'مرّ منسا موسى، سلطان إمبراطورية مالي، بتمبكتو في رحلة حجه سنة 1324 م، وفي عهدها بُني جامع جينجيريبر سنة 1327 م '
                                            'على يد المعماري أبو إسحاق الساحلي.',
                                            'بعد معركة تونديبي سنة 1591 م سيطر الجيش السعدي المغربي على تمبكتو ونُفي علماؤها إلى مراكش، ومنهم أحمد بابا '
                                            'التمبكتي الذي عاد سنة 1608 م.',
                                            'تحفظ تمبكتو مئات آلاف المخطوطات بالعربية وبالحروف العجمية في الفلك والطب والفقه، وسُجلت المدينة في قائمة التراث '
                                            'العالمي لليونسكو سنة 1988 م، وأُجلت مخطوطاتها إلى باماكو سنة 2012–2013 هرباً من التخريب.'],
                         'historiographical_notes': 'تعتمد الروايات على مؤرخي السودان الغربي (السعدي وتاريخ الفتاش) وعلى وصف الرحالة (ابن بطوطة، ليون '
                                                    'الأفريقي، رينيه كاييه 1828)، مع توثيق حديث لمشروع اليونسكو ومعهد أحمد بابا.',
                         'primary_and_secondary_sources': ['عبد الرحمن السعدي: تاريخ السودان، تحقيق أ.د. عمر سالم، منشورات جامعة تمبكتو.',
                                                           'UNESCO World Heritage List: Timbuktu (ref. 119, inscribed 1988).',
                                                           'معهد أحمد بابا للدراسات العليا والبحوث الإسلامية (CEDRAB)، تمبكتو: توثيق حفظ المخطوطات.'],
                         'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية ومطبوعات تاريخية لتمبكتو وجوامعها ومخطوطاتها من ويكيميديا كومنز تحت الملكية '
                                              'العامة أو رخصة المشاع الإبداعي.',
                         'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #تمبكتو #مالي #المخطوطات_الإفريقية #وثائقي #short #viral #fyp'},
 'scenes': [{'scene_num': 1,
             'shot_type': 'لقطة واسعة لجامع سنكوري الطيني في تمبكتو',
             'is_night_scene': False,
             'arabic_sentence': 'في قلب الصحراء الكبرى، مدينة طينية خبّأت كنزاً لا يصدق.',
             'caption_chunks': ['في قلب الصحراء الكبرى', 'مدينة طينية خبّأت', 'كنزاً لا يصدق!'],
             'wikimedia_exact_files': ['File:Sankore Mosque in Timbuktu.jpg'],
             'wikimedia_queries': ['Sankore Mosque Timbuktu', 'Timbuktu mosque']},
            {'scene_num': 2,
             'shot_type': 'مطبوع تاريخي لمدينة تمبكتو',
             'is_night_scene': False,
             'arabic_sentence': 'تمبكتو، سنة 1100 ميلادية: بئر صغير حوّل الصحراء لطريق ذهب.',
             'caption_chunks': ['تمبكتو سنة 1100 ميلادية', 'بئر صغير حوّل الصحراء', 'لطريق ذهب'],
             'wikimedia_exact_files': ['File:Caillie 1830 Timbuktu view.jpg'],
             'wikimedia_queries': ['Timbuktu Mali', 'Timbuktu mosque']},
            {'scene_num': 3,
             'shot_type': 'لقطة لحياة يومية وقوافل في تمبكتو',
             'is_night_scene': False,
             'arabic_sentence': 'القوافل جابت الملح من تغازة والذهب من الجنوب، وتمبكتو كبرت.',
             'caption_chunks': ['القوافل جابت الملح', 'من تغازة والذهب من الجنوب', 'وتمبكتو كبرت'],
             'wikimedia_exact_files': ['File:Donkeys, Timbuktu.jpg'],
             'wikimedia_queries': ['Timbuktu Mali', 'Sankore Mosque Timbuktu']},
            {'scene_num': 4,
             'shot_type': 'نقش تاريخي لجامع سنكوري',
             'is_night_scene': False,
             'arabic_sentence': 'سنة 1324، منسا موسى مرّ منها في رحلة حج غيّرت التاريخ.',
             'caption_chunks': ['سنة 1324', 'منسا موسى مرّ منها', 'في رحلة حج غيّرت التاريخ'],
             'wikimedia_exact_files': ['File:Dubois 1896 p279 Timbuktu Sankore Mosque.jpg'],
             'wikimedia_queries': ['Timbuktu Mali', 'Timbuktu manuscripts']},
            {'scene_num': 5,
             'shot_type': 'لقطة لجامع جينجيريبر الطيني',
             'is_night_scene': False,
             'arabic_sentence': 'وفي 1327، المعماري أبو إسحاق الساحلي بنى جامع جينجيريبر بالطين.',
             'caption_chunks': ['وفي 1327', 'المعماري أبو إسحاق الساحلي', 'بنى جامع جينجيريبر بالطين'],
             'wikimedia_exact_files': ['File:Djinguereber in Timbuktu.jpg'],
             'wikimedia_queries': ['Djinguereber mosque Timbuktu', 'Timbuktu mosque']},
            {'scene_num': 6,
             'shot_type': 'صفحة مخطوطة في الفلك والرياضيات',
             'is_night_scene': False,
             'arabic_sentence': 'الطلبة كانوا يجوا من غرب أفريقيا، والكتب كانت أغلى من الذهب.',
             'caption_chunks': ['الطلبة كانوا يجوا', 'من غرب أفريقيا', 'والكتب كانت أغلى من الذهب'],
             'wikimedia_exact_files': ['File:Timbuktu-manuscripts-astronomy-mathematics.jpg'],
             'wikimedia_queries': ['Timbuktu manuscripts', 'Timbuktu manuscript pages']},
            {'scene_num': 7,
             'shot_type': 'صفحات مخطوطات عربية وعجمية',
             'is_night_scene': False,
             'arabic_sentence': 'المخطوطات اتكتبت بالعربية وبحروف عجمية، في الفلك والطب والفقه.',
             'caption_chunks': ['المخطوطات اتكتبت بالعربية', 'وبحروف عجمية', 'في الفلك والطب والفقه'],
             'wikimedia_exact_files': ['File:Timbuktu-139077.jpg'],
             'wikimedia_queries': ['Timbuktu manuscript pages', 'Timbuktu manuscripts']},
            {'scene_num': 8,
             'shot_type': 'فناء جامع قديم في تمبكتو',
             'is_night_scene': False,
             'arabic_sentence': 'سنة 1591، جيش مغربي عبر الصحراء ودكّ المدينة، والعلماء اتشردوا.',
             'caption_chunks': ['سنة 1591', 'جيش مغربي عبر الصحراء', 'ودكّ المدينة والعلماء اتشردوا'],
             'wikimedia_exact_files': ['File:Djingareiber cour.jpg'],
             'wikimedia_queries': ['Timbuktu mosque', 'Timbuktu Mali']},
            {'scene_num': 9,
             'shot_type': 'مبنى معهد أحمد بابا في تمبكتو',
             'is_night_scene': False,
             'arabic_sentence': 'أحمد بابا، أشهر عالم فيها، اتنفى لمراكش، ورجع سنة 1608.',
             'caption_chunks': ['أحمد بابا أشهر عالم فيها', 'اتنفى لمراكش', 'ورجعلها سنة 1608'],
             'wikimedia_exact_files': ['File:CEDRHAB Timbuktu.jpg'],
             'wikimedia_queries': ['Timbuktu Mali', 'Timbuktu manuscripts']},
            {'scene_num': 10,
             'shot_type': 'لقطة لأرشفة ورقمنة المخطوطات',
             'is_night_scene': False,
             'arabic_sentence': 'النهاردة، أكتر من 300 ألف مخطوط اتحفظوا، وفريق بيدجتلهم واحد واحد.',
             'caption_chunks': ['النهاردة أكتر من 300 ألف مخطوط', 'اتحفظوا', 'وفريق بيدجتلهم واحد واحد'],
             'wikimedia_exact_files': ['File:Digitizing ancient documents.jpg'],
             'wikimedia_queries': ['Timbuktu manuscripts', 'Timbuktu manuscript pages']}]},
{'topic_id': 'al_azhar_fatimid_970',
 'title': 'الأزهر: جامع بناه الفاطميون سنة 970 فبقى أقدم جامعة شغالة في العالم! #مخطوطات_منسية #shorts',
 'historical_metadata': {'event_name': 'بناء جامع الأزهر بالقاهرة الفاطمية وتحوّله إلى مؤسسة تعليمية',
                         'historical_period': 'من 970 م (359 هـ) حتى العصر الحديث',
                         'key_figures': ['جوهر الصقلي، قائد جيش المعز لدين الله الفاطمي',
                                         'الخليفة المعز لدين الله الفاطمي',
                                         'الوزير يعقوب بن كلس',
                                         'صلاح الدين الأيوبي'],
                         'verified_facts': ['بدأ جوهر الصقلي بناء جامع الأزهر سنة 970 ميلادية (359 هـ) بأمر الخليفة الفاطمي المعز لدين الله، وأُقيمت أول صلاة '
                                            'فيه سنة 972 م، وسُمّي الأزهر نسبة إلى فاطمة الزهراء.',
                                            'سنة 988 م وقف الوزير يعقوب بن كلس أوقافاً على الجامع لتدريس العلوم، وهي السنة التي يربطها المؤرخون ببداية الأزهر '
                                            'كمؤسسة تعليمية.',
                                            'بعد انتهاء الدولة الفاطمية سنة 1171 م على يد صلاح الدين الأيوبي تراجع دور الأزهر، ثم أعاد السلاطين المماليك بناءه '
                                            'وتوسعته، ومن آثارهم مآذن قايتباي والغوري.',
                                            'صدر قانون تطوير الأزهر سنة 1961 م فأُضيفت كليات حديثة مثل الطب والهندسة إلى جانب العلوم الشرعية واللغوية.'],
                         'historiographical_notes': 'تعتمد الروايات على المقريزي في «الخطط» وابن تغري بردي في «النجوم الزاهرة» لتواريخ البناء والوقف، مع '
                                                    'دراسات حديثة عن تاريخ الجامع الأزهر ومكتبته.',
                         'primary_and_secondary_sources': ['المقريزي (ت. 845 هـ): المواعظ والاعتبار بذكر الخطط والآثار، دار الكتب العلمية.',
                                                           'ابن تغري بردي (ت. 874 هـ): النجوم الزاهرة في ملوك مصر والقاهرة.',
                                                           'مكتبة الأزهر: فهرس المخطوطات العربية المحفوظة بالأزهر الشريف.'],
                         'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية للجامع الأزهر ومآذنه وأروقته وصوراً تاريخية لطلابه من ويكيميديا كومنز تحت الملكية '
                                              'العامة أو رخصة المشاع الإبداعي.',
                         'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #الأزهر #القاهرة #الفاطميون #وثائقي #short #viral #fyp'},
 'scenes': [{'scene_num': 1,
             'shot_type': 'لقطة عامة لجامع الأزهر بالقاهرة',
             'is_night_scene': False,
             'arabic_sentence': 'القاهرة، سنة 970: جيش الفاطميين بيبني جامع جديد جنب القصر.',
             'caption_chunks': ['القاهرة سنة 970', 'جيش الفاطميين بيبني', 'جامع جديد جنب القصر'],
             'wikimedia_exact_files': ['File:Cairo - Islamic district - Al Azhar Mosque and University.JPG'],
             'wikimedia_queries': ['Al-Azhar mosque Cairo', 'Al-Azhar mosque facade']},
            {'scene_num': 2,
             'shot_type': 'لقطة لمعالم القاهرة الفاطمية',
             'is_night_scene': False,
             'arabic_sentence': 'جوهر الصقلي بدأ البناء بأمر الخليفة المعز لدين الله الفاطمي.',
             'caption_chunks': ['جوهر الصقلي بدأ البناء', 'بأمر الخليفة المعز', 'لدين الله الفاطمي'],
             'wikimedia_exact_files': ['File:Egypt, Cairo, Islamic Fatimid Cairo.jpg'],
             'wikimedia_queries': ['Fatimid Cairo architecture', 'Al-Azhar mosque Cairo']},
            {'scene_num': 3,
             'shot_type': 'لقطة لواجهة الجامع ومآذنه',
             'is_night_scene': False,
             'arabic_sentence': 'وسمّوه الأزهر على اسم فاطمة الزهراء، بنت النبي محمد.',
             'caption_chunks': ['وسمّوه الأزهر', 'على اسم فاطمة الزهراء', 'بنت النبي محمد'],
             'wikimedia_exact_files': ['File:The Al-Azhar Mosque in Cairo 2026 01.jpg'],
             'wikimedia_queries': ['Al-Azhar mosque facade', 'Al-Azhar mosque Cairo']},
            {'scene_num': 4,
             'shot_type': 'لقطة لفناء الجامع',
             'is_night_scene': False,
             'arabic_sentence': 'أول صلاة فيه كانت سنة 972، وبعدها بقى مكان للدرس.',
             'caption_chunks': ['أول صلاة فيه كانت سنة 972', 'وبعدها بقى', 'مكان للدرس'],
             'wikimedia_exact_files': ['File:Architectural views and courtyard details of the Al-Azhar Mosque in Cairo 01.jpg'],
             'wikimedia_queries': ['Al-Azhar mosque courtyard', 'Al-Azhar mosque facade']},
            {'scene_num': 5,
             'shot_type': 'لقطة لمشهد تعليمي داخل الجامع',
             'is_night_scene': False,
             'arabic_sentence': 'سنة 988، الوزير ابن كلس وقف عليه أوقاف للتدريس والعلوم.',
             'caption_chunks': ['سنة 988', 'الوزير ابن كلس وقف عليه', 'أوقاف للتدريس والعلوم'],
             'wikimedia_exact_files': ['File:Sebah, Pascal (1823-1886) - n. 021 - Mosquée El-Azhar (étudiants) - Cairo - 1880s.jpg'],
             'wikimedia_queries': ['Al-Azhar students', 'Al-Azhar mosque Cairo']},
            {'scene_num': 6,
             'shot_type': 'لقطة لطلبة يدرسون في الجامع',
             'is_night_scene': False,
             'arabic_sentence': 'وبقى أقدم جامعة شغالة في العالم، بتدرّس الدين واللغة والفقه.',
             'caption_chunks': ['وبقى أقدم جامعة شغالة', 'في العالم بتدرّس', 'الدين واللغة والفقه'],
             'wikimedia_exact_files': ['File:Interior of Al Azhar. The Mohammedan University. Egypt. Students at work. (n.d.) - front - TIMEA.jpg'],
             'wikimedia_queries': ['Al-Azhar students', 'Al-Azhar mosque courtyard']},
            {'scene_num': 7,
             'shot_type': 'لقطة لسقف الجامع وزخارفه',
             'is_night_scene': False,
             'arabic_sentence': 'لما جه صلاح الدين سنة 1171، الدولة الفاطمية انتهت والأزهر ضعف.',
             'caption_chunks': ['لما جه صلاح الدين سنة 1171', 'الدولة الفاطمية انتهت', 'والأزهر ضعف'],
             'wikimedia_exact_files': ['File:Inteerior ceiling near Qibla.jpg'],
             'wikimedia_queries': ['Al-Azhar mosque Cairo', 'Al-Azhar mosque courtyard']},
            {'scene_num': 8,
             'shot_type': 'لقطة لمئذنة قايتباي',
             'is_night_scene': False,
             'arabic_sentence': 'بس السلاطين المماليك رجّعوه أقوى، وبنوا مآذن قايتباي والغوري.',
             'caption_chunks': ['بس السلاطين المماليك', 'رجّعوه أقوى وبنوا', 'مآذن قايتباي والغوري'],
             'wikimedia_exact_files': ['File:Al-Azhar Qaytbay minaret DSCF9836.jpg'],
             'wikimedia_queries': ['Al-Azhar Qaytbay minaret', 'Al-Azhar mosque minaret']},
            {'scene_num': 9,
             'shot_type': 'لقطة لمئذنة الغوري',
             'is_night_scene': False,
             'arabic_sentence': 'وفي 1961، اتضافت كليات حديثة زي الطب والهندسة.',
             'caption_chunks': ['وفي 1961', 'اتضافت كليات حديثة', 'زي الطب والهندسة'],
             'wikimedia_exact_files': ['File:Al-Ghuri Minaret in Al-Azhar Mosque.jpg'],
             'wikimedia_queries': ['Al-Ghuri minaret Al-Azhar', 'Al-Azhar Qaytbay minaret']},
            {'scene_num': 10,
             'shot_type': 'لقطة لفناء الجامع في العصر الحديث',
             'is_night_scene': False,
             'arabic_sentence': 'النهاردة، مكتبته فيها مخطوطات نادرة، وصوته لسه بيوصل لكل العالم.',
             'caption_chunks': ['النهاردة مكتبته فيها', 'مخطوطات نادرة وصوته', 'لسه بيوصل لكل العالم'],
             'wikimedia_exact_files': ['File:Courtyard of Al-Azhar Mosque.jpg'],
             'wikimedia_queries': ['Al-Azhar mosque courtyard', 'Al-Azhar mosque Cairo']}]},
 {'topic_id': 'maragheh_observatory_tusi',
  'title': 'مرصد مراغة: المغول بنوا أعظم مرصد فلكي في العالم عشان يعرفوا المستقبل! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء مرصد مراغة في عهد الإلخانيين ووظيفته في نهضة الفلك الإسلامي',
                          'historical_period': 'منتصف القرن السابع الهجري / الثالث عشر الميلادي (بدأ البناء 1259 م) '
                                               'حتى مطلع القرن الثامن الهجري',
                          'key_figures': ['نصير الدين الطوسي، أول مدير للمرصد',
                                          'هولاكو خان، مؤسس الدولة الإلخانية وممول المرصد',
                                          'مؤيد الدين العرضي، المشرف على البناء وصناعة الآلات',
                                          'قطب الدين الشيرازي، من علماء المرصد',
                                          'أباقا خان، ابن هولاكو، وفي عهده نُشر الزيج الإيلخاني'],
                          'verified_facts': ['بدأ بناء المرصد في مراغة سنة 1259 ميلادية في عهد هولاكو، واستمر البناء '
                                             'بين ثلاث وخمس سنوات، وأشرف على البناء مؤيد الدين العرضي.',
                                             'أوقف هولاكو أوقافاً لتمويل المرصد، ويُعد أول حاكم يموّل مرصداً فلكياً '
                                             'من أوقاف الدولة.',
                                             'ضم المرصد برجاً مركزياً دائرياً وورشة لصناعة الآلات ومدرسة ومكتبة '
                                             'كبيرة، ومن آلاته الربع الجداري والإسطرلاب والكرة السماوية.',
                                             'اجتمع فيه علماء من بلاد الإسلام ومن الصين، وظل يعمل أكثر من خمسين سنة '
                                             'بعد وفاة مؤسسه.',
                                             'بعد نحو اثني عشر عاماً من الأرصاد جُمعت نتائج العمل في «الزيج '
                                             'الإيلخاني» الذي نُشر في عهد أباقا خان.',
                                             'من إسهامات الطوسي الرياضية فيه «الزوج» الذي يصف حركة الكواكب بحركة '
                                             'دائرية منتظمة، وتوجد نسخته في مخطوطات محفوظة اليوم.'],
                          'historiographical_notes': 'تعتمد تفاصيل البناء والتمويل على رشيد الدين فضل الله الهمذاني '
                                                     'في «جامع التواريخ» وعلى أوصاف المؤرخين للأوقاف الإيلخانية، مع '
                                                     'دراسات حديثة عن أرصاد مراغة في الستينيات والسبعينيات من القرن '
                                                     'الثالث عشر. أما الروايات الشعبية عن مئات الآلاف من الكتب في '
                                                     'مكتبته فلم تُثبت بأرقام دقيقة، وقد تعرّضت المكتبة للنهب والضياع '
                                                     'بعد تراجع رعاية الدولة للمرصد.',
                          'primary_and_secondary_sources': ['رشيد الدين فضل الله الهمذاني (ت. 718 هـ): جامع التواريخ، '
                                                            'قسم تاريخ الإلخانيين.',
                                                            'حاجي خليفة (ت. 1067 هـ): كشف الظنون، في التعريف بالزيج '
                                                            'الإيلخاني.',
                                                            'Aydın Sayılı: The Observatory in Islam and its Place in '
                                                            'the General History of the Observatory (1960).',
                                                            'S. Mohammad Mozaffari: Astronomical observations at the '
                                                            'Maragha observatory in the 1260s-1270s, Archive for '
                                                            'History of Exact Sciences 72 (2018).'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية لأطلال مرصد مراغة وصوراً لمخطوطات فلكية '
                                               'وآلات رصد تاريخية من ويكيميديا كومنز تحت الملكية العامة أو رخصة '
                                               'المشاع الإبداعي.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #مرصد_مراغة #الطوسي #الفلك_الإسلامي #المغول '
                                      '#short #viral #fyp'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لقلعة ألموت على قمة الجبل (Alamut Castle)',
              'is_night_scene': False,
              'arabic_sentence': 'سنة 1256 المغول خدوا قلعة ألموت، ولقوا فيها عالم فلك كبير.',
              'caption_chunks': ['سنة 1256 المغول', 'خدوا قلعة ألموت', 'ولقوا فيها عالم فلك كبير'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Alamut castle Iran', 'Alamut fortress Qazvin']},
             {'scene_num': 2,
              'shot_type': 'لوحة تاريخية لنصير الدين الطوسي بين علمائه (Nasir al-Din al-Tusi)',
              'is_night_scene': False,
              'arabic_sentence': 'هولاكو عيّنه وزير، وطلب منه جداول فلك جديدة للإمبراطورية.',
              'caption_chunks': ['هولاكو عيّنه وزير', 'وطلب منه جداول فلك', 'جديدة للإمبراطورية'],
              'wikimedia_exact_files': ['File:Nasir al-Din al-Tusi at observatory.jpg'],
              'wikimedia_queries': ['Nasir al-Din al-Tusi observatory painting', 'Nasir al-Din al-Tusi portrait']},
             {'scene_num': 3,
              'shot_type': 'لقطة واسعة لتل مرصد مراغة (Maragheh Observatory Hill)',
              'is_night_scene': False,
              'arabic_sentence': 'فبنى له مرصد مراغة سنة 1259، أول حاكم يموّله من الأوقاف.',
              'caption_chunks': ['فبنى له مرصد مراغة', 'سنة 1259', 'أول حاكم يموّله من الأوقاف'],
              'wikimedia_exact_files': ['File:Maragha Observatory panorama.jpg'],
              'wikimedia_queries': ['Maragha Observatory panorama', 'Maragheh observatory hill']},
             {'scene_num': 4,
              'shot_type': 'لقطة قريبة لأطلال البرج المركزي (Central Tower Ruins)',
              'is_night_scene': False,
              'arabic_sentence': 'بيقولوا الطوسي وعده يتنبأ بالمستقبل، فبنى له المرصد فوراً.',
              'caption_chunks': ['بيقولوا الطوسي وعده', 'يتنبأ بالمستقبل', 'فبنى له المرصد فوراً'],
              'wikimedia_exact_files': ['File:Maragheh Observatory 01.JPG'],
              'wikimedia_queries': ['Maragheh Observatory central tower', 'Maragha observatory ruins']},
             {'scene_num': 5,
              'shot_type': 'لقطة لأساسات الغرف والورشة في المرصد (Observatory Foundations)',
              'is_night_scene': False,
              'arabic_sentence': 'المرصد كان مبنى دائري، وفيه مدرسة ومكتبة ضخمة وورشة للآلات.',
              'caption_chunks': ['المرصد كان مبنى دائري', 'وفيه مدرسة ومكتبة ضخمة', 'وورشة للآلات'],
              'wikimedia_exact_files': ['File:Maragheh Observatory 02.JPG'],
              'wikimedia_queries': ['Maragheh observatory foundations', 'Maragha observatory excavation']},
             {'scene_num': 6,
              'shot_type': 'لقطة لربع جداري وإسطرلاب نحاسي (Mural Quadrant and Astrolabe)',
              'is_night_scene': False,
              'arabic_sentence': 'جواه ربع جداري ضخم، وإسطرلاب، وكرة نحاسية مطعّمة بالفضة.',
              'caption_chunks': ['جواه ربع جداري ضخم', 'وإسطرلاب', 'وكرة نحاسية مطعّمة بالفضة'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['brass astrolabe museum', 'armillary sphere brass instrument']},
             {'scene_num': 7,
              'shot_type': 'لقطة لصفحة من مخطوطة الزيج الإيلخاني (Zij-i Ilkhani Manuscript)',
              'is_night_scene': False,
              'arabic_sentence': 'اشتغل فيه مية عالم، جم من كل بلاد الإسلام ومن الصين.',
              'caption_chunks': ['اشتغل فيه مية عالم', 'جم من كل بلاد الإسلام', 'ومن الصين'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Zij-i Ilkhani manuscript', 'Ilkhanid astronomy manuscript page']},
             {'scene_num': 8,
              'shot_type': 'لقطة لصفحة جداول فلكية عربية (Arabic Astronomical Tables)',
              'is_night_scene': False,
              'arabic_sentence': 'وبعد 12 سنة، طلّعوا «الزيج الإيلخاني»، جداول فلك استُخدمت قرون.',
              'caption_chunks': ['وبعد 12 سنة طلّعوا', '«الزيج الإيلخاني»', 'جداول فلك استُخدمت قرون'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Arabic astronomy manuscript tables',
                                    'medieval Islamic astronomical table manuscript']},
             {'scene_num': 9,
              'shot_type': 'لقطة لرسم «الزوج» في مخطوطة فاتيكانية (Tusi Couple Diagram)',
              'is_night_scene': False,
              'arabic_sentence': 'وجوهرته «الزوج»، اللي فسّر حركة الكواكب، ومخطوطته في الفاتيكان.',
              'caption_chunks': ['وجوهرته «الزوج»', 'اللي فسّر حركة الكواكب', 'ومخطوطته في الفاتيكان'],
              'wikimedia_exact_files': ['File:Tusi couple from Vat. Arabic ms 319.jpg'],
              'wikimedia_queries': ['Tusi couple', 'Tusi couple Vatican manuscript']},
             {'scene_num': 10,
              'shot_type': 'لقطة لمرصد أولغ بك بسمرقند امتداداً لفكرة مراغة (Ulugh Beg Observatory)',
              'is_night_scene': False,
              'arabic_sentence': 'بعد موت هولاكو، فقد التمويل وبقى أطلال، بس فكرته بنت مراصد بعده.',
              'caption_chunks': ['بعد موت هولاكو فقد التمويل', 'وبقى أطلال', 'بس فكرته بنت مراصد بعده'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Ulugh Beg observatory Samarkand', 'Ulugh Beg observatory remains']}]}
,
 {'topic_id': 'al_mustansiriyya_baghdad_1233',
  'title': 'المستنصرية: أول جامعة تجمع المذاهب الأربعة وكان فيها ساعة مائية عجيبة! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء المدرسة المستنصرية في بغداد ووظيفتها كأول مؤسسة تعليم عالٍ تجمع المذاهب '
                                        'الأربعة',
                          'historical_period': 'القرن السابع الهجري / الثالث عشر الميلادي (أُسست 1227 وافتُتحت '
                                               'للدراسة في 6 أبريل 1233)',
                          'key_figures': ['الخليفة العباسي المستنصر بالله',
                                          'علي بن ثعلب، صانع الساعة المائية',
                                          'ابن الفوطي، مؤرخ ومكتبيّ المدرسة'],
                          'verified_facts': ['أنشأها الخليفة العباسي المستنصر، وبلغت تكلفتها سبعمئة ألف دينار، '
                                             'وافتُتحت للدراسة في السادس من أبريل سنة 1233.',
                                             'كانت أول مدرسة تجمع تدريس المذاهب الأربعة (الحنفي والشافعي والمالكي '
                                             'والحنبلي) في مؤسسة واحدة، وألهمت المدرسة الصالحية في القاهرة.',
                                             'كان الطالب يحصل على السكن والكسوة والطعام وراتب شهري، وفيها دار للحديث '
                                             'ودار للقرآن، وأُسكن فيها ثلاثون يتيماً.',
                                             'ضمت كلية للطب ومستشفى وصيدلية، فكان طالب الطب يتعلم ويتدرب في المكان '
                                             'نفسه.',
                                             'في سنة 1235 رُكِّبت في مدخلها ساعة مائية إعلانية ضخمة من صنع علي بن '
                                             'ثعلب، وصفتها المصادر بفتحات وطيور وأقراص تُعلن الساعات ليلاً ونهاراً.',
                                             'بدأت مكتبتها بثمانين ألف مجلد، وتذكر بعض الروايات أنها بلغت أربعمئة '
                                             'ألف، وهي أرقام يرجّح الباحثون المبالغة فيها.',
                                             'أضرّ بها سقوط بغداد على يد المغول سنة 1258، ثم خرّب تيمور بغداد مرتين '
                                             '(1392 و1400) فتوقفت الدراسة وتفرقت الكتب.',
                                             'بقيت لقرون مخزناً عسكرياً وخاناً للتجار، حتى رمّمتها الحكومة العراقية '
                                             'سنة 1960، وهي اليوم جزء من الجامعة المستنصرية.'],
                          'historiographical_notes': 'تعتمد تفاصيل التأسيس والتكلفة والساعة المائية على ما نقله ابن '
                                                     'الفوطي في «الحوادث الجامعة» وعلى ابن الأثير في «الكامل»، مع '
                                                     'دراسات معمارية حديثة عن المدرسة. أما أرقام مكتبتها فمضطربة في '
                                                     'المصادر (ثمانون ألفاً وأربعمئة ألف) ولا يصح عرضها كأرقام مؤكدة، '
                                                     'ولذلك تُذكر في الحلقة بصيغة «بيقولوا».',
                          'primary_and_secondary_sources': ['ابن الفوطي (ت. 723 هـ): الحوادث الجامعة والتجارب النافعة '
                                                            'في المئة السابعة.',
                                                            'ابن الأثير (ت. 630 هـ): الكامل في التاريخ.',
                                                            'UNESCO World Heritage Centre: Historical Features of the '
                                                            'Tigris River in Baghdad Rusafa (Tentative List).',
                                                            'Donald R. Hill: Arabic Mechanical Engineering: Survey of '
                                                            'the Historical Sources, Arabic Sciences and Philosophy '
                                                            '1(2), 1991.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية للمدرسة المستنصرية في بغداد وصفحات '
                                               'مخطوطات ورسوماً تاريخية من ويكيميديا كومنز تحت الملكية العامة أو رخصة '
                                               'المشاع الإبداعي.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #بغداد #المستنصرية #العصر_العباسي #المغول '
                                      '#short #viral #fyp'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لواجهة المدرسة المستنصرية على ضفة دجلة (Mustansiriyya Facade)',
              'is_night_scene': False,
              'arabic_sentence': 'بغداد ١٢٣٣: الخليفة المستنصر فتح مدرسة كلفته ٧٠٠ ألف دينار.',
              'caption_chunks': ['بغداد ١٢٣٣', 'الخليفة المستنصر فتح مدرسة', 'كلفته ٧٠٠ ألف دينار'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['المدرسة المستنصرية', 'Mustansiriya madrasa Baghdad']},
             {'scene_num': 2,
              'shot_type': 'لقطة للفناء والأيوانات الأربعة (Four-Iwan Courtyard)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمها المستنصرية، أول جامعة تجمع المذاهب الأربعة في مكان واحد.',
              'caption_chunks': ['اسمها المستنصرية', 'أول جامعة تجمع المذاهب الأربعة', 'في مكان واحد'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Mustansiriya madrasa', 'Mustansiriya madrasa Baghdad']},
             {'scene_num': 3,
              'shot_type': 'لقطة لغرف الطلبة والأروقة (Student Cells Corridors)',
              'is_night_scene': False,
              'arabic_sentence': 'الطالب كان بيلاقي سكن وأكل وكسوة وراتب شهري.',
              'caption_chunks': ['الطالب كان بيلاقي', 'سكن وأكل وكسوة', 'وراتب شهري'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Al-Mustansriah School', 'Mustansiriya']},
             {'scene_num': 4,
              'shot_type': 'لقطة لرواق دار الحديث والممرات (Dar al-Hadith Hallway)',
              'is_night_scene': False,
              'arabic_sentence': 'وفيها دار حديث ودار قرآن، و٣٠ يتيم بيتعلموا فيها.',
              'caption_chunks': ['وفيها دار حديث', 'ودار قرآن', 'و٣٠ يتيم بيتعلموا فيها'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Abbasid Palace Baghdad', 'Mustansiriya']},
             {'scene_num': 5,
              'shot_type': 'لقطة لبيمارستان إسلامي قديم (Medieval Islamic Bimaristan)',
              'is_night_scene': False,
              'arabic_sentence': 'وفيها كلية طب ومستشفى، الطالب بيتعلم جوه البيمارستان.',
              'caption_chunks': ['وفيها كلية طب ومستشفى', 'الطالب بيتعلم', 'جوه البيمارستان'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['bimaristan hospital Islamic', 'Mustansiriya']},
             {'scene_num': 6,
              'shot_type': 'لقطة لرسم ساعة مائية من مخطوطة الجزري (Water Clock Manuscript)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي بابها ساعة مائية، طيور ذهبية بتعلن الساعة بكرات نحاس.',
              'caption_chunks': ['وفي بابها ساعة مائية', 'طيور ذهبية بتعلن الساعة', 'بكرات نحاس'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['water clock al-Jazari manuscript', 'al-Jazari clock manuscript']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمخطوطات وكتب قديمة (Old Manuscripts Collection)',
              'is_night_scene': False,
              'arabic_sentence': 'مكتبتها بدأت بـ٨٠ ألف كتاب، وبيقولوا وصلت ٤٠٠ ألف.',
              'caption_chunks': ['مكتبتها بدأت بـ٨٠ ألف كتاب', 'وبيقولوا', 'وصلت ٤٠٠ ألف'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['المدرسة المستنصرية', 'Mustansiriya']},
             {'scene_num': 8,
              'shot_type': 'لوحة تاريخية لسقوط بغداد على المغول ١٢٥٨ (Siege of Baghdad)',
              'is_night_scene': False,
              'arabic_sentence': 'سنة ١٢٥٨ المغول خدوا بغداد، المدرسة اتضررت وكتبها نجت.',
              'caption_chunks': ['سنة ١٢٥٨ المغول خدوا بغداد', 'المدرسة اتضررت', 'وكتبها نجت'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Siege of Baghdad 1258', 'Baghdad 1258 manuscript']},
             {'scene_num': 9,
              'shot_type': 'لقطة تاريخية لتيمور (Timur Portrait)',
              'is_night_scene': False,
              'arabic_sentence': 'وبعدها تيمور خرّب بغداد مرتين، والكتب اتفرقت والعلما هاجروا.',
              'caption_chunks': ['وبعدها تيمور خرّب بغداد مرتين', 'والكتب اتفرقت', 'والعلما هاجروا'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Timur portrait', 'Timur historical painting']},
             {'scene_num': 10,
              'shot_type': 'لقطة للمدرسة بعد الترميم (Restored Madrasa Today)',
              'is_night_scene': False,
              'arabic_sentence': 'بقت مخزن عسكري، لحد ما العراق رمّمها سنة ١٩٦٠ ورجّعها جامعة.',
              'caption_chunks': ['بقت مخزن عسكري', 'لحد ما العراق رمّمها سنة ١٩٦٠', 'ورجّعها جامعة'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Mustansiriya', 'المدرسة المستنصرية']}]}
,
 {'topic_id': 'kairouan_great_mosque_670',
  'title': 'جامع القيروان: أقدم جامع في المغرب ومكتبته فيها مخطوطات من القرن التاسع! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء جامع القيروان (جامع عقبة بن نافع) ومكتبته من أقدم مكتبات المخطوطات في '
                                        'المغرب',
                          'historical_period': 'من سنة 50 هـ / 670-671 م حتى اليوم (البناء الحالي أغلبُه من القرن '
                                               'التاسع الميلادي في العهد الأغلبي)',
                          'key_figures': ['عقبة بن نافع، القائد الذي أسس القيروان وبنى الجامع الأول',
                                          'الأغالبة، بُناة الشكل الحالي في القرن الثالث الهجري / التاسع الميلادي',
                                          'أوكتاف هودا ورينيه باسيه، مستشرقان فرنسيان وصفا خزانة مخطوطات الجامع'],
                          'verified_facts': ['أسّس عقبة بن نافع مدينة القيروان سنة 50 هـ (670-671 م)، وبنى معها '
                                             'الجامع الذي يُعرف باسمه.',
                                             'الجامع من أقدم دور العبادة في العالم الإسلامي، ومساحته تزيد على تسعة '
                                             'آلاف متر مربع، ومحيطه نحو 405 أمتار، وفيه صحن رخامي وقاعة صلاة بأعمدة.',
                                             'شكله الحالي أغلبُه من القرن الثالث الهجري / التاسع الميلادي في عهد '
                                             'الدولة الأغلبية، مع ترميمات لاحقة.',
                                             'مئذنته برج مربع ضخم من القرن التاسع، وتُعد نموذجاً لمآذن المغرب.',
                                             'من مكتبة الجامع تأتي مجموعة كبيرة من الرقوق والمخطوطات، أقدمها من النصف '
                                             'الثاني من القرن التاسع الميلادي.',
                                             'وصف المستشرقان الفرنسيان أوكتاف هودا ورينيه باسيه هذه المجموعة منذ '
                                             'أواخر القرن التاسع عشر.',
                                             'نُقلت مجموعة كبيرة من مخطوطات الجامع إلى متحف رقادة على نحو عشرة '
                                             'كيلومترات جنوب غرب القيروان.',
                                             'سُجّلت مدينة القيروان في قائمة التراث العالمي لليونسكو سنة 1988.'],
                          'historiographical_notes': 'تواريخ التأسيس والبناء تعتمد على المؤرخين العرب (ابن عذاري في '
                                                     '«البيان المغرب»، والنويري) وعلى الدراسات الأثرية الحديثة '
                                                     'للمعماريين، أما وصف خزانة المخطوطات فيعتمد على تقارير '
                                                     'المستشرقين الفرنسيين في أواخر القرن التاسع عشر وعلى فهارس '
                                                     'المتحف الوطني برقادة. مساحة الجامع ومحيطه أرقام تقريبية تختلف '
                                                     'قليلاً بين المصادر.',
                          'primary_and_secondary_sources': ['ابن عذاري المراكشي: البيان المغرب في أخبار الأندلس '
                                                            'والمغرب.',
                                                            'UNESCO World Heritage Centre: Kairouan (inscribed 1988).',
                                                            'Octave Houdas & René Basset: وصف مجموعة مخطوطات جامع '
                                                            'القيروان (أواخر القرن التاسع عشر).',
                                                            'المتحف الوطني برقادة: فهارس المخطوطات والرقوق.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية لجامع القيروان ومئذنته وصحنه وأعمدته '
                                               'وصوراً لمخطوطات ورقوق من ويكيميديا كومنز تحت الملكية العامة أو رخصة '
                                               'المشاع الإبداعي.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #القيروان #تونس #الأغالبة #المساجد #short '
                                      '#viral #fyp'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة عامة لجامع القيروان من بعيد (Great Mosque of Kairouan)',
              'is_night_scene': False,
              'arabic_sentence': 'سنة ٦٧٠ عقبة بن نافع بنى القيروان وأول جامع فيها.',
              'caption_chunks': ['سنة ٦٧٠', 'عقبة بن نافع بنى القيروان', 'وأول جامع فيها'],
              'wikimedia_exact_files': ["File:Vue aérienne de la Grande Mosquée de Kairouan - aerial view of Kairouan's Great Mosque.jpg",
                                        'File:Minaret, mur et contreforts de la Grande Mosquée de Kairouan.jpg'],
              'wikimedia_queries': ['incategory:"Great Mosque of Kairouan" intitle:"Kairouan"',
                                    'intitle:"Mosquée Okba" Kairouan',
                                    'intitle:"Mosquée de Kairouan" minaret']},
             {'scene_num': 2,
              'shot_type': 'لقطة لواجهة الجامع والأبواب (Mosque Facade Doors)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمه جامع عقبة، واتبنى مع تأسيس المدينة نفسها.',
              'caption_chunks': ['اسمه جامع عقبة', 'واتبنى مع تأسيس', 'المدينة نفسها'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Great Mosque of Kairouan', 'Kairouan mosque courtyard']},
             {'scene_num': 3,
              'shot_type': 'لقطة للصحن والأروقة (Courtyard and Porticoes)',
              'is_night_scene': False,
              'arabic_sentence': 'أقدم جامع في المغرب، وكل مساجد المغرب اتبنت على شكله.',
              'caption_chunks': ['أقدم جامع في المغرب', 'وكل مساجد المغرب', 'اتبننت على شكله'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan mosque courtyard', 'Kairouan medina']},
             {'scene_num': 4,
              'shot_type': 'لقطة لقاعة الصلاة والأعمدة الرخامية (Prayer Hall Columns)',
              'is_night_scene': False,
              'arabic_sentence': 'الأغالبة بنوا شكله الحالي في القرن التاسع بأعمدة رخام.',
              'caption_chunks': ['الأغالبة بنوا شكله الحالي', 'في القرن التاسع', 'بأعمدة رخام'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan prayer hall columns', 'Great Mosque of Kairouan']},
             {'scene_num': 5,
              'shot_type': 'لقطة للمئذنة المربعة الضخمة (Square Minaret)',
              'is_night_scene': False,
              'arabic_sentence': 'مئذنته برج مربع ضخم، بقت موديل لكل مآذن المغرب.',
              'caption_chunks': ['مئذنته برج مربع ضخم', 'بقت موديل', 'لكل مآذن المغرب'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan mosque minaret', 'Great Mosque of Kairouan minaret']},
             {'scene_num': 6,
              'shot_type': 'لقطة لمخطوطات ورقوق قديمة (Old Manuscripts and Parchments)',
              'is_night_scene': False,
              'arabic_sentence': 'وفي الجامع مكتبة فيها مخطوطات ورقوق أقدمها من القرن التاسع.',
              'caption_chunks': ['وفي الجامع مكتبة', 'فيها مخطوطات ورقوق', 'أقدمها من القرن التاسع'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan manuscript', 'old Arabic manuscript parchment']},
             {'scene_num': 7,
              'shot_type': 'لقطة لصفحة مخطوطة بخط كوفي قديم (Early Kufic Manuscript Page)',
              'is_night_scene': False,
              'arabic_sentence': 'مستشرقين فرنسيين وصفوها في القرن التسعتاشر، هواد وباسيه.',
              'caption_chunks': ['مستشرقين فرنسيين وصفوها', 'في القرن التسعتاشر', 'هواد وباسيه'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan manuscript', 'Kufic Quran manuscript page']},
             {'scene_num': 8,
              'shot_type': 'لقطة لمتحف رقادة (Raqqada Museum)',
              'is_night_scene': False,
              'arabic_sentence': 'والمخطوطات دي اتنقلت لمتحف رقادة، عشرة كيلو من القيروان.',
              'caption_chunks': ['والمخطوطات دي اتنقلت', 'لمتحف رقادة', 'عشرة كيلو من القيروان'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Raqqada museum', 'Kairouan manuscript']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمدينة القيروان القديمة (Kairouan Old Town)',
              'is_night_scene': False,
              'arabic_sentence': 'الجامع لسه قايم، والقيروان كلها تراث عالمي من ١٩٨٨.',
              'caption_chunks': ['الجامع لسه قايم', 'والقيروان كلها تراث عالمي', 'من ١٩٨٨'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Kairouan medina', 'Great Mosque of Kairouan']},
             {'scene_num': 10,
              'shot_type': 'لقطة أخيرة للجامع وقت الغروب (Mosque at Dusk)',
              'is_night_scene': False,
              'arabic_sentence': 'جامع واحد عمره ألف وثلاثمية سنة، لسه بيصلي فيه الناس.',
              'caption_chunks': ['جامع واحد عمره', 'ألف وثلاثمية سنة', 'لسه بيصلي فيه الناس'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Great Mosque of Kairouan', 'Kairouan mosque minaret']}]}
,
 {'topic_id': 'al_zahiriyya_damascus_library_1277',
  'title': 'الظاهرية بدمشق: مدرسة مملوكية بقت أكبر خزانة مخطوطات في الشام! #مخطوطات_منسية #shorts',
  'historical_metadata': {'event_name': 'بناء المدرسة الظاهرية بدمشق وتحوّلها إلى دار الكتب الظاهرية',
                          'historical_period': 'من 676-678 هـ / 1277-1279 م حتى اليوم (المجموعة نُقلت لاحقاً إلى '
                                               'مكتبة الأسد الوطنية)',
                          'key_figures': ['السلطان الظاهر بيبرس، باني المدرسة ودفينها',
                                          'علماء دمشق والمفتين الذين درّسوا في المدرسة في العهد المملوكي',
                                          'إدارة المكتبة في العهد العثماني، التي جمعت مخطوطات دمشق في المبنى'],
                          'verified_facts': ['بنى السلطان الظاهر بيبرس المدرسة الظاهرية بدمشق بين سنتي 676 و678 هـ '
                                             '(1277-1279 م)، خارج باب الفراديس.',
                                             'دُفن بيبرس في المدرسة، وضريحه فيها إلى اليوم.',
                                             'كانت المدرسة من مدارس دمشق الكبرى في العهد المملوكي، ودرّس فيها عدد من '
                                             'كبار العلماء.',
                                             'في أواخر العهد العثماني جُمعت في المبنى مجموعة كبيرة من مخطوطات دمشق، '
                                             'فعُرفت بدار الكتب الظاهرية.',
                                             'ضمّت المجموعة آلاف المخطوطات في الفقه والتفسير والطب والفلك والتاريخ '
                                             'واللغة.',
                                             'من بينها نسخ بخط مؤلفيها ومصاحف قديمة، وهي من أهم خزائن المخطوطات في '
                                             'بلاد الشام.',
                                             'نُقلت المجموعة في العقود الأخيرة إلى مكتبة الأسد الوطنية بدمشق، وبقي '
                                             'المبنى وضريح بيبرس في مكانهما.'],
                          'historiographical_notes': 'تواريخ البناء تعتمد على المصادر المملوكية (ابن كثير في «البداية '
                                                     'والنهاية»، والمقريزي) وعلى دراسات العمارة المملوكية الحديثة، '
                                                     'وتختلف المصادر في سنة الإتمام بين 676 و678 هـ. أعداد المخطوطات '
                                                     'تقديرية وتختلف بين الفهارس القديمة والحديثة، ولذلك ذُكرت في '
                                                     'الحلقة بصيغة «آلاف» لا برقم محدد. تفاصيل نقل المجموعة تعتمد على '
                                                     'منشورات وزارة الثقافة السورية ومكتبة الأسد.',
                          'primary_and_secondary_sources': ['ابن كثير: البداية والنهاية (حوادث 676-678 هـ).',
                                                            'المقريزي: السلوك لمعرفة دول الملوك.',
                                                            'Doris Behrens-Abouseif: Islamic Architecture in Cairo '
                                                            'and the Mamluk style (سياق العمارة المملوكية).',
                                                            'فهارس دار الكتب الظاهرية ومكتبة الأسد الوطنية بدمشق.'],
                          'visual_disclosure': 'المشاهد تعرض صوراً فوتوغرافية لمدارس دمشق ومدينتها القديمة وصوراً '
                                               'لمخطوطات ومصاحف من ويكيميديا كومنز تحت الملكية العامة أو رخصة المشاع '
                                               'الإبداعي.',
                          'hashtags': '#التاريخ_الإسلامي #مخطوطات_منسية #دمشق #سوريا #المماليك #المكتبات #short '
                                      '#viral #fyp'},
  'scenes': [{'scene_num': 1,
              'shot_type': 'لقطة لمدينة دمشق القديمة (Damascus Old City)',
              'is_night_scene': False,
              'arabic_sentence': 'في دمشق المملوكية، بيبرس بنى مدرسة كبيرة جنب باب الفراديس.',
              'caption_chunks': ['في دمشق المملوكية', 'بيبرس بنى مدرسة كبيرة', 'جنب باب الفراديس'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Damascus old city', 'Mamluk Damascus']},
             {'scene_num': 2,
              'shot_type': 'لقطة لمدرسة مملوكية بواجهة حجرية (Mamluk Madrasa Facade)',
              'is_night_scene': False,
              'arabic_sentence': 'اسمها الظاهرية، وكانت من أكبر مدارس الشام في الفتوى والتعليم.',
              'caption_chunks': ['اسمها الظاهرية', 'وكانت من أكبر مدارس الشام', 'في الفتوى والتعليم'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Damascus madrasa', 'Mamluk Damascus']},
             {'scene_num': 3,
              'shot_type': 'لقطة لباب أو مدخل أثري مملوكي (Mamluk Portal)',
              'is_night_scene': False,
              'arabic_sentence': 'بيبرس نفسه اتدفن جواها، وضريحه لسه في نفس المكان.',
              'caption_chunks': ['بيبرس نفسه اتدفن جواها', 'وضريحه لسه', 'في نفس المكان'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Mamluk Damascus', 'Damascus madrasa']},
             {'scene_num': 4,
              'shot_type': 'لقطة لصحن مدرسة مملوكية بأقواس حجرية (Madrasa Courtyard Arches)',
              'is_night_scene': False,
              'arabic_sentence': 'بعد قرون، المدرسة دي بقت أكبر خزانة مخطوطات في الشام.',
              'caption_chunks': ['بعد قرون', 'المدرسة دي بقت أكبر', 'خزانة مخطوطات في الشام'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Damascus madrasa', 'Damascus old city']},
             {'scene_num': 5,
              'shot_type': 'لقطة لصفحة مخطوطة عربية قديمة (Old Arabic Manuscript Page)',
              'is_night_scene': False,
              'arabic_sentence': 'في آخر القرن التسعتاشر، جُمّعت فيها مخطوطات دمشق كلها.',
              'caption_chunks': ['في آخر القرن التسعتاشر', 'جُمّعت فيها', 'مخطوطات دمشق كلها'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Arabic manuscript', 'Quran manuscript']},
             {'scene_num': 6,
              'shot_type': 'لقطة لمصحف مخطوط بخط قديم (Early Quran Manuscript)',
              'is_night_scene': False,
              'arabic_sentence': 'بقى فيها آلاف المخطوطات، في الفقه والطب والفلك والتاريخ.',
              'caption_chunks': ['بقى فيها آلاف المخطوطات', 'في الفقه والطب', 'والفلك والتاريخ'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Quran manuscript', 'Arabic manuscript']},
             {'scene_num': 7,
              'shot_type': 'لقطة لمصحف مذهّب (Illuminated Quran)',
              'is_night_scene': False,
              'arabic_sentence': 'فيها نسخ بخط المؤلفين نفسهم، ومصاحف من قرون بعيدة.',
              'caption_chunks': ['فيها نسخ بخط', 'المؤلفين نفسهم', 'ومصاحف من قرون بعيدة'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['illuminated Quran', 'Quran manuscript folio']},
             {'scene_num': 8,
              'shot_type': 'لقطة لصفحة مخطوطة بزخرفة (Decorated Manuscript Page)',
              'is_night_scene': False,
              'arabic_sentence': 'العلماء كانوا بيجوا من كل مكان يقرأوا فيها وينسخوا منها.',
              'caption_chunks': ['العلماء كانوا بيجوا', 'من كل مكان يقرأوا فيها', 'وينسخوا منها'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Arabic manuscript', 'Quran manuscript folio']},
             {'scene_num': 9,
              'shot_type': 'لقطة لمبنى أثري في دمشق (Historic Building Damascus)',
              'is_night_scene': False,
              'arabic_sentence': 'المجموعة اتنقلت لمكتبة الأسد الوطنية، والمبنى لسه واقف.',
              'caption_chunks': ['المجموعة اتنقلت', 'لمكتبة الأسد الوطنية', 'والمبنى لسه واقف'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Damascus old city', 'Mamluk Damascus']},
             {'scene_num': 10,
              'shot_type': 'لقطة أخيرة لدمشق القديمة (Damascus Skyline)',
              'is_night_scene': False,
              'arabic_sentence': 'مدرسة عمرها سبعمية سنة، بقت ذاكرة الشام كلها في الورق.',
              'caption_chunks': ['مدرسة عمرها سبعمية سنة', 'بقت ذاكرة الشام', 'كلها في الورق'],
              'wikimedia_exact_files': [],
              'wikimedia_queries': ['Damascus old city', 'Damascus madrasa']}]}
,
{
    'topic_id': 'qalhat_ancient_city_oman',
    'title': 'قلهات ١٣١١: ميناء عماني حكمته ملكة وزاره ابن بطوطة #مخطوطات_منسية',
    'historical_metadata': {
        'event_name': 'مدينة قلهات: الميناء الرئيسي لساحل عمان الشرقي في عهد أمراء هرمز',
        'historical_period': 'من القرن الحادي عشر إلى القرن الخامس عشر الميلادي، وذروتها في القرن الرابع عشر',
        'key_figures': [
            'الملكة بيبي مريم، حاكمة قلهات وهرمز بعد وفاة زوجها الأمير أياز سنة ١٣١١/١٣١٢',
            'ابن بطوطة، زار المدينة في القرن الرابع عشر ووصف أسواقها وجامعها',
            'ماركو بولو، زارها في القرن الثالث عشر وذكرها باسم Calatu',
            'أفونسو دي ألبوكيرك، استولى على المدينة سنة ١٥٠٧',
        ],
        'verified_facts': [
            'كانت قلهات ميناء رئيسياً على الساحل الشرقي لشبه الجزيرة العربية، وتطورت بين القرنين الحادي عشر والخامس عشر في عهد أمراء هرمز.',
            'قدمت المدينة شهادات أثرية على التبادل التجاري بين ساحل الجزيرة العربية الشرقي وشرق أفريقيا والهند والصين وجنوب شرق آسيا.',
            'زارها ابن بطوطة في القرن الرابع عشر، وذكر أن فيها أسواقاً حسنة وأن جامعها من أجمل الجوامع، وأنه بنته بيبي مريم وكانت حيطانه من القاشاني.',
            'بعد وفاة الأمير أياز سنة ١٣١١/١٣١٢ تولت بيبي مريم حكم قلهات وهرمز.',
            'كانت المدينة محاطة بأسوار داخلية وخارجية تضم بيوتاً ودكاكين، وفيها خزانات مياه محفورة في الصخر.',
            'استولى عليها أفونسو دي ألبوكيرك سنة ١٥٠٧، وكانت التجارة قد تحولت إلى مسقط قبل ذلك.',
            'بحث جيولوجي أثري من جامعة بون سنة ٢٠١٩ رجّح أن نشاط الزلازل على صدع قلهات سبب محتمل في انحدار المدينة.',
            'أُدرجت مدينة قلهات التاريخية في قائمة التراث العالمي لليونسكو سنة ٢٠١٨.',
        ],
        'historiographical_notes': 'الروايات القديمة عن قلهات تعتمد أساساً على رحلة ابن بطوطة ووصف ماركو بولو، وكلاهما مرّ بالميناء في ذروته. أما سبب انحدار المدينة فمصادره متعددة: انتقال التجارة إلى مسقط، ثم الاستيلاء البرتغالي سنة ١٥٠٧، ويضيف البحث الجيولوجي الحديث عاملاً طبيعياً هو نشاط صدع قلهات الزلزالي. لم يُحسم أي عامل منفرد كسبب وحيد، ولذلك يُعرض السبب الزلزالي في الحلقة كترجيح بحثي لا كحقيقة نهائية.',
        'primary_and_secondary_sources': [
            'اليونسكو، مركز التراث العالمي: ملف مدينة قلهات التاريخية رقم 1537، https://whc.unesco.org/en/list/1537/',
            'ابن بطوطة: تحفة النظار في غرائب الأمصار وعجائب الأسفار (رحلة ابن بطوطة)، طبعة بيكادور ٢٠٠٢، ص ٩٦–٩٨ و٣٠٨.',
            'ويكيبيديا الإنجليزية: Qalhat، https://en.wikipedia.org/wiki/Qalhat',
            'Ermertz, Kázmér, Adolphs, Falkenroth, Hoffmann: Geoarchaeological Evidence for the Decline of the Medieval City of Qalhat, Oman، Open Quaternary 5(1): 8، ٢٠١٩.',
        ],
        'visual_disclosure': 'المشاهد البصرية صور فوتوغرافية موثقة لأطلال مدينة قلهات وضريح بيبي مريم وشقف القاشاني المكتشفة في جامعها، من ويكيميديا كومنز (رخصة المشاع الإبداعي/الملكية العامة)، ولا تُعرض كصور من العصر الوسيط.',
    },
    'scenes': [
        {'scene_num': 1,
         'shot_type': 'لقطة افتتاحية واسعة لسهل قلهات الساحلي والأطلال (Wide Establishing Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'في القرن الرابع عشر، كانت قلهات تاني أكبر مدينة في مملكة هرمز!',
         'caption_chunks': ['في القرن الرابع عشر:', 'كانت قلهات تاني أكبر مدينة', 'في مملكة هرمز!'],
         'wikimedia_exact_files': ['File:Qalhat, veduta, 01.jpg', 'File:Qalhat 01.jpg'],
         'wikimedia_queries': ['Qalhat Oman ancient city', 'Qalhat ruins coast']},
        {'scene_num': 2,
         'shot_type': 'لقطة بطولية لضريح بيبي مريم على التل (Hero Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'البناء اللي فاضل ده ضريح الملكة بيبي مريم، اللي حكمت المدينة بنفسها.',
         'caption_chunks': ['البناء اللي فاضل ده', 'ضريح الملكة بيبي مريم', 'اللي حكمت المدينة بنفسها!'],
         'wikimedia_exact_files': ['File:Bibi Maryam mausoleum.jpg', 'File:Qalhat, mausoleo di Bibi Maryam, xiv secolo, 08.jpg'],
         'wikimedia_queries': ['Bibi Maryam mausoleum Qalhat', 'Qalhat mausoleum']},
        {'scene_num': 3,
         'shot_type': 'لقطة جانبية لضريح بيبي مريم وقت الغروب (Side Historical Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'بعد موت جوزها الأمير أياز سنة ١٣١١، مسكت قلهات وهرمز لوحدها.',
         'caption_chunks': ['بعد موت جوزها الأمير أياز', 'سنة ١٣١١', 'مسكت قلهات وهرمز لوحدها!'],
         'wikimedia_exact_files': ['File:Qalhat, mausoleo di Bibi Maryam, xiv secolo, 03.jpg', 'File:Bibi Maryam mausoleum.jpg'],
         'wikimedia_queries': ['Bibi Maryam mausoleum side', 'Qalhat tomb']},
        {'scene_num': 4,
         'shot_type': 'لقطة قريبة لشقفة قاشاني عليها كتابة (Artifact Close-Up)',
         'is_night_scene': False,
         'arabic_sentence': 'ابن بطوطة زارها وقال إن جامعها من أجمل الجوامع، وحيطانه قاشاني!',
         'caption_chunks': ['ابن بطوطة زارها وقال', 'إن جامعها من أجمل الجوامع', 'وحيطانه كانت قاشاني!'],
         'wikimedia_exact_files': ['File:Iran, kashan, frammento di mattonella, da qalhat in oman, 1270-1310 ca.jpg'],
         'wikimedia_queries': ['Qalhat glazed tile fragment', 'qashani tile Qalhat']},
        {'scene_num': 5,
         'shot_type': 'لقطة لعرض متحفي لقاشاني الجامع (Museum Artifact Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'القاشاني الأزرق ده اتلقى في الجامع، ومعاه آثار جت من فارس والصين.',
         'caption_chunks': ['القاشاني الأزرق ده اتلقى في الجامع', 'ومعاه آثار جت من فارس', 'والصين!'],
         'wikimedia_exact_files': ['File:Oman, mattonelle smaltate dalla grande moscheda di qalhat, xiv-xv secolo, 01.jpg'],
         'wikimedia_queries': ['Qalhat mosque tiles museum', 'glazed tiles Qalhat']},
        {'scene_num': 6,
         'shot_type': 'لقطة لقوس خزان المياه الحجري (Historical Structure Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'وكان فيها خزانات ميه محفورة في الصخر، عشان تعيش في قلب الصحرا.',
         'caption_chunks': ['وكان فيها خزانات ميه', 'محفورة في الصخر', 'عشان تعيش في قلب الصحرا!'],
         'wikimedia_exact_files': ['File:Qalhat, antica cisterna 03.jpg', 'File:Qalhat, antica cisterna 06.jpg'],
         'wikimedia_queries': ['Qalhat ancient cistern', 'Qalhat water reservoir']},
        {'scene_num': 7,
         'shot_type': 'لقطة واسعة لأرض الأطلال والحجارة (Wide Ruins Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'المدينة كانت حواليها أسوار داخلية وخارجية، وجواها بيوت ودكاكين.',
         'caption_chunks': ['المدينة كانت حواليها', 'أسوار داخلية وخارجية', 'وجواها بيوت ودكاكين!'],
         'wikimedia_exact_files': ['File:Qalhat, antica cisterna 05.jpg', 'File:Qalhat 01.jpg'],
         'wikimedia_queries': ['Qalhat walls ruins', 'Qalhat archaeological site']},
        {'scene_num': 8,
         'shot_type': 'لقطة أفق البحر من موقع المدينة (Sea Horizon Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'ومن هنا كانت السفن تشيل البضايع لهند والصين وشرق أفريقيا!',
         'caption_chunks': ['ومن هنا كانت السفن تشيل البضايع', 'لهند والصين', 'وشرق أفريقيا!'],
         'wikimedia_exact_files': ['File:Bibi Maryam Mausoleum 07.jpg', 'File:Qalhat, veduta, 01.jpg'],
         'wikimedia_queries': ['Qalhat sea view', 'Qalhat coast horizon']},
        {'scene_num': 9,
         'shot_type': 'لقطة للجداء فوق حجارة الأطلال (Life in Ruins Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'ولما التجارة اتحولت لمسقط، فضلت قلهات تفضى، والبرتغاليين خدوها سنة ١٥٠٧.',
         'caption_chunks': ['ولما التجارة اتحولت لمسقط', 'فضلت قلهات تفضى', 'والبرتغاليين خدوها سنة ١٥٠٧!'],
         'wikimedia_exact_files': ['File:Goats wandering amid the ruins of the medieval Islamic city of Qalhat, Oman (1).jpg'],
         'wikimedia_queries': ['Qalhat goats ruins', 'Qalhat abandoned city']},
        {'scene_num': 10,
         'shot_type': 'لقطة ختامية للسهل والتلال حول قلهات (Finale Landscape Shot)',
         'is_night_scene': False,
         'arabic_sentence': 'وبحث حديث رجّح إن الزلازل ساعدت على موتها! اشترك للمزيد من التاريخ.',
         'caption_chunks': ['وبحث حديث رجّح', 'إن الزلازل ساعدت على موتها!', 'اشترك للمزيد من التاريخ الموثق!'],
         'wikimedia_exact_files': ['File:Qalhat, veduta, 01.jpg', 'File:Qalhat 01.jpg'],
         'wikimedia_queries': ['Qalhat landscape hills', 'Qalhat plain']},
    ],
},
]

# حلقات مؤجلة: شخصيات شديدة الشهرة لا تناسب اتجاه القناة الجديد (شخصيات وأحداث ومعارك غير مشهورة).
# لا تُنتج ولا تُنشر ما دامت في هذه القائمة؛ إزالة المعرّف منها تعيدها للتداول.
PARKED_TOPICS = {
    "al_khwarizmi_algebra_algorithms",
    "al_idrisi_world_map_tabula_rogeriana",
    "ibn_al_haytham_optics_camera_obscura",
}
for _ep in DOCUMENTED_HISTORICAL_EPISODES:
    if _ep["topic_id"] in PARKED_TOPICS:
        _ep["parked"] = True

# قائمة النشر المعتمدة تحريرياً (بالترتيب): لا يُنتج ولا يُنشر إلا ما في هذه القائمة.
# كل حلقة هنا مرّت على مراجعة بصرية لكل مشاهدها العشرة وعلى تدقيق مصادرها، ولا تُضاف إليها حلقة
# قبل التحقق من صورها فعلياً على ويكيميديا كومنز. إذا فرغت القائمة يتوقف المصنع بأمان ولا ينشر شيئاً
# غير مُراجع أبداً، حتى لو كان ذلك يعني يوماً بلا فيديو.
# قائمة النشر المعتمدة تحريرياً (بالترتيب): لا يُنتج ولا يُنشر إلا ما في هذه القائمة،
# وبعد مراجعة بصرية فعلية لكل مشاهدها. فرّغناها بقرار المالك (٢٠ ديسمبر ٢٠٢٦):
# أُزيلت الشخصيات الشديدة الشهرة (الخوارزمي، الإدريسي، ابن الهيثم) لأنها تخالف اتجاه القناة،
# وأُزيلت الحلقات التي لم تجتز الفحص البصري (مراغة، المستنصرية، القيروان، الظاهرية)،
# وباقي الحلقات القديمة منشورة بالفعل ومسجّلة في uploaded_topics فلا تُنتج مرة أخرى.
# لا تُضاف حلقة إلا بعد كتابتها وتدقيق مصادرها وفحص صورها بصرياً.
VETTED_PUBLISH_QUEUE = ["qalhat_ancient_city_oman"]  # أُعيد فتحها 27/12/2026 بحلقة قلهات: مراجعة بصرية لكل صورها على كومنز، ومصدران مستقلان (اليونسكو + رحلة ابن بطوطة)
# =========================================================================================
# 3. محرك الجدولة المتتابعة بتوقيت القاهرة (Africa/Cairo DST-Aware Sequential Scheduler)
# =========================================================================================
def compute_cairo_730pm_utc_iso(target_day: date) -> Tuple[str, str]:
    """
    حساب موعد النشر الساعة 7:30 مساءً بتوقيت مصر (Africa/Cairo) بدقة تامة
    مع مراعاة التوقيت الصيفي (UTC+3) والتوقيت الشتوي (UTC+2) تلقائياً،
    وإرجاع: (local_cairo_iso, utc_publish_at_iso).
    """
    cairo_tz = ZoneInfo("Africa/Cairo")
    local_dt = datetime.combine(target_day, dt_time(19, 30, 0), tzinfo=cairo_tz)
    utc_dt = local_dt.astimezone(timezone.utc)
    return local_dt.isoformat(), utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def load_schedule_ledger() -> Dict[str, Any]:
    # السجل الدائم يوثق رسمياً الفيديوهات العشرة السابقة التي نزلت على القناة لمنع تكرار أي منها نهائياً
    previously_published = {
        "cordoba_lost_library_v3": {"verified": True, "title": "خزانة قرطبة العظمى"},
        "cordoba_lost_library": {"verified": True, "title": "خزانة قرطبة العظمى"},
        "yarmouk_khaled_v3": {"verified": True, "title": "معركة اليرموك"},
        "yarmouk_khaled": {"verified": True, "title": "معركة اليرموك"},
        "ain_jalut_mongols_v3": {"verified": True, "title": "معركة عين جالوت"},
        "ain_jalut_mongols": {"verified": True, "title": "معركة عين جالوت"},
        "hattin_saladin_v3": {"verified": True, "title": "معركة حطين"},
        "hattin_saladin": {"verified": True, "title": "معركة حطين"},
        "damascus_steel_nanotech_v3": {"verified": True, "title": "الفولاذ الدمشقي"},
        "damascus_steel": {"verified": True, "title": "الفولاذ الدمشقي"},
        "constantinople_conquest_v3": {"verified": True, "title": "فتح القسطنطينية"},
        "constantinople_conquest": {"verified": True, "title": "فتح القسطنطينية"},
        "tariq_andalus_v3": {"verified": True, "title": "طارق بن زياد وفتح الأندلس"},
        "tariq_andalus": {"verified": True, "title": "طارق بن زياد وفتح الأندلس"},
        "house_of_wisdom_baghdad_v3": {"verified": True, "title": "بيت الحكمة في بغداد"},
        "house_of_wisdom_baghdad": {"verified": True, "title": "بيت الحكمة في بغداد"},
        "malazgirt_alp_arslan_v3": {"verified": True, "title": "معركة ملاذكرد"},
        "malazgirt_alp_arslan": {"verified": True, "title": "معركة ملاذكرد"},
        "wadi_makhazin_three_kings_v3": {"verified": True, "title": "معركة الملوك الثلاثة"},
        "wadi_makhazin_three_kings": {"verified": True, "title": "معركة الملوك الثلاثة"}
    }

    default_data = {
        "scheduled_slots": {},
        "uploaded_topics": previously_published.copy(),
        "last_scheduled_date": "2026-11-04"
    }

    if os.path.exists(SCHEDULE_LEDGER_FILE):
        try:
            with open(SCHEDULE_LEDGER_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("scheduled_slots", {})
                    data.setdefault("uploaded_topics", {})
                    data.setdefault("last_scheduled_date", "2026-11-04")
                    # دمج الفيديوهات السابقة لمنع تكرار أي منها
                    for k, v in previously_published.items():
                        data["uploaded_topics"].setdefault(k, v)
                    return data
        except Exception:
            pass
    return default_data


def save_schedule_ledger(ledger: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(SCHEDULE_LEDGER_FILE), exist_ok=True)
    with open(SCHEDULE_LEDGER_FILE, "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)


def get_next_available_schedule_dates(
    count: int,
    youtube_service: Optional[Any] = None,
    reference_today: Optional[date] = None,
    force_start_from_today: bool = True
) -> List[Tuple[date, str, str]]:
    """
    تحديد مواعيد النشر اليومية المتتالية بمعدل فيديو واحد يومياً الساعة 7:30 مساءً بتوقيت مصر،
    بحيث تبدأ من اليوم التالي لآخر موعد محجوز في السجل أو القناة لمواصلة الجدولة المتسلسلة التراكمية.
    """
    cairo_tz = ZoneInfo("Africa/Cairo")
    now_cairo = datetime.now(cairo_tz)
    today_cairo = reference_today or now_cairo.date()

    ledger = load_schedule_ledger()
    occupied_dates = set(ledger.get("scheduled_slots", {}).keys())
    latest_date: Optional[date] = None

    if ledger.get("last_scheduled_date"):
        try:
            latest_date = date.fromisoformat(ledger["last_scheduled_date"])
        except Exception:
            pass

    # إذا كان هناك اتصال مباشر بيوتيوب، نستعلم عن الفيديوهات المجدولة الحالية
    if youtube_service is not None:
        try:
            ch_res = youtube_service.channels().list(part="contentDetails", mine=True).execute()
            uploads_id = ch_res["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
            pl_res = youtube_service.playlistItems().list(part="contentDetails", playlistId=uploads_id, maxResults=50).execute()
            v_ids = [it["contentDetails"]["videoId"] for it in pl_res.get("items", [])]
            if v_ids:
                v_res = youtube_service.videos().list(part="status", id=",".join(v_ids[:50])).execute()
                for item in v_res.get("items", []):
                    pub_at = item.get("status", {}).get("publishAt")
                    if pub_at:
                        dt_utc = datetime.fromisoformat(pub_at.replace("Z", "+00:00"))
                        dt_cairo_day = dt_utc.astimezone(cairo_tz).date()
                        occupied_dates.add(dt_cairo_day.isoformat())
                        if latest_date is None or dt_cairo_day > latest_date:
                            latest_date = dt_cairo_day
        except Exception:
            pass

    # تحديد أول موعد متاح
    cutoff_today = datetime.combine(today_cairo, dt_time(19, 30), tzinfo=cairo_tz)
    earliest_possible = today_cairo if now_cairo < cutoff_today else today_cairo + timedelta(days=1)
    _force_start = os.environ.get("SCHEDULE_START_DATE", "").strip()
    if _force_start:
        try:
            earliest_possible = max(earliest_possible, date.fromisoformat(_force_start))
            print(f"📌 SCHEDULE_START_DATE: أول موعد مسموح {earliest_possible.isoformat()}")
        except Exception:
            print("⚠️ SCHEDULE_START_DATE غير صالح:", _force_start)

    if latest_date and latest_date >= earliest_possible:
        cursor_day = latest_date + timedelta(days=1)
    else:
        cursor_day = earliest_possible

    slots: List[Tuple[date, str, str]] = []
    while len(slots) < count:
        if cursor_day.isoformat() not in occupied_dates:
            dt_cairo = datetime.combine(cursor_day, dt_time(19, 30), tzinfo=cairo_tz)
            dt_utc = dt_cairo.astimezone(ZoneInfo("UTC"))
            slots.append((cursor_day, dt_cairo.isoformat(), dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")))
        cursor_day += timedelta(days=1)

    return slots


# =========================================================================================
# 4. دوال الفحص البصري، منع التكرار، وحقوق الاستخدام (QA, Deduplication & Licensing)
# =========================================================================================
def compute_sha256_bytes(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()


def compute_dhash_64bit(pil_img: Image.Image) -> str:
    gray = pil_img.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bit_string = "".join("1" if b else "0" for b in diff.flatten())
    return f"{int(bit_string, 2):016x}"


def hamming_distance_hex(hash_a: str, hash_b: str) -> int:
    try:
        return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")
    except Exception:
        return 64


def load_dedup_registry() -> Dict[str, Any]:
    if os.path.exists(VISUAL_REGISTRY_FILE):
        try:
            with open(VISUAL_REGISTRY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("sha256_to_scene", {})
                    data.setdefault("dhash_to_scene", {})
                    data.setdefault("history_log", [])
                    return data
        except Exception:
            pass
    return {"sha256_to_scene": {}, "dhash_to_scene": {}, "history_log": []}


def save_dedup_registry(registry: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(VISUAL_REGISTRY_FILE), exist_ok=True)
    with open(VISUAL_REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(registry, f, ensure_ascii=False, indent=2)


def validate_and_analyze_image_bytes(
    raw_bytes: bytes,
    is_night_scene: bool = False,
    min_w: int = MIN_SOURCE_WIDTH,
    min_h: int = MIN_SOURCE_HEIGHT
) -> Dict[str, Any]:
    result = {
        "valid": False,
        "reason": "",
        "width": 0,
        "height": 0,
        "luma_mean": 0.0,
        "luma_std": 0.0,
        "dark_pixel_ratio": 1.0,
        "sha256": "",
        "dhash": "",
        "pil_image": None
    }

    if not raw_bytes or len(raw_bytes) < 4096:
        result["reason"] = f"ملف صورة فارغ أو صغير جداً ({len(raw_bytes) if raw_bytes else 0} bytes)"
        return result

    try:
        ver_im = Image.open(io.BytesIO(raw_bytes))
        ver_im.verify()
    except Exception as e:
        result["reason"] = f"ملف صورة تالف (PIL verify failed: {e})"
        return result

    try:
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception as e:
        result["reason"] = f"تعذر فك ترميز الصورة إلى RGB ({e})"
        return result

    w, h = im.size
    result["width"] = w
    result["height"] = h
    if w < min_w or h < min_h:
        result["reason"] = f"أبعاد الصورة الأصلية ({w}x{h}) أقل من الحد الأدنى المسموح ({min_w}x{min_h})"
        return result

    arr = np.asarray(im, dtype=np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    luma_mean = float(np.mean(luma))
    luma_std = float(np.std(luma))
    dark_ratio = float(np.mean(luma < 12.0))

    result["luma_mean"] = round(luma_mean, 2)
    result["luma_std"] = round(luma_std, 2)
    result["dark_pixel_ratio"] = round(dark_ratio, 4)

    min_luma = MIN_LUMA_NIGHT if is_night_scene else MIN_LUMA_STANDARD
    min_std = MIN_CONTRAST_STD_NIGHT if is_night_scene else MIN_CONTRAST_STD_STANDARD

    if luma_mean < min_luma:
        result["reason"] = f"مشهد معتم جداً أو أسود (السطوع={luma_mean:.1f} < الحد الأدنى {min_luma})"
        return result

    if luma_mean > MAX_LUMA_OVEREXPOSED:
        result["reason"] = f"مشهد محترق الإضاءة أو أبيض سادة (السطوع={luma_mean:.1f})"
        return result

    if luma_std < min_std:
        result["reason"] = f"مشهد سادة أو باهت عديم التفاصيل (التباين المعياري={luma_std:.1f} < {min_std})"
        return result

    if dark_ratio > 0.85 and not is_night_scene:
        result["reason"] = f"نسبة البكسلات السوداء مرتفعة جداً ({dark_ratio*100:.1f}%)"
        return result

    result["sha256"] = compute_sha256_bytes(raw_bytes)
    result["dhash"] = compute_dhash_64bit(im)
    result["pil_image"] = im
    result["valid"] = True
    result["reason"] = "اجتاز فحص سلامة الملف والدقة والسطوع والتباين"
    return result


def check_image_duplication(
    sha256_hex: str,
    dhash_hex: str,
    in_video_registry: Dict[str, Any],
    persistent_registry: Dict[str, Any],
    current_topic_prefix: str
) -> Tuple[bool, str]:
    if sha256_hex in in_video_registry.get("sha256_to_scene", {}):
        prev_scene = in_video_registry["sha256_to_scene"][sha256_hex]
        return True, f"تطابق تام SHA-256 مع مشهد سابق داخل نفس الفيديو ({prev_scene})"

    for existing_dhash, scene_label in in_video_registry.get("dhash_to_scene", {}).items():
        dist = hamming_distance_hex(dhash_hex, existing_dhash)
        if dist <= MAX_DHASH_HAMMING_DISTANCE:
            return True, f"تشابه بصري مكرر (dHash Hamming={dist}) مع مشهد داخل نفس الفيديو ({scene_label})"

    for existing_sha, scene_label in persistent_registry.get("sha256_to_scene", {}).items():
        if existing_sha == sha256_hex and not scene_label.startswith(current_topic_prefix):
            return True, f"تطابق تام SHA-256 مع فيديو سابق ({scene_label})"

    for existing_dhash, scene_label in persistent_registry.get("dhash_to_scene", {}).items():
        if not scene_label.startswith(current_topic_prefix):
            dist = hamming_distance_hex(dhash_hex, existing_dhash)
            if dist <= MAX_DHASH_HAMMING_DISTANCE:
                return True, f"تشابه بصري مكرر (dHash Hamming={dist}) مع فيديو سابق ({scene_label})"

    return False, "صورة فريدة غير مكررة داخل الفيديو ولا في الفيديوهات السابقة"


def download_wikimedia_image_with_license(iinfo: Dict[str, Any], title: str, headers: Dict[str, str]) -> Optional[Tuple[bytes, str, str, str]]:
    title_low = title.lower()
    if any(k in title_low for k in FORBIDDEN_TITLE_SUBSTRINGS):
        return None

    mime = iinfo.get("mime", "").lower()
    if not any(m in mime for m in ["jpeg", "jpg", "png"]):
        return None

    w = int(iinfo.get("width", 0))
    h = int(iinfo.get("height", 0))
    if w < MIN_SOURCE_WIDTH or h < MIN_SOURCE_HEIGHT:
        return None

    extmeta = iinfo.get("extmetadata", {})
    license_short = extmeta.get("LicenseShortName", {}).get("value", "Public Domain / Wikimedia Commons Free License")
    artist_raw = extmeta.get("Artist", {}).get("value", "Wikimedia Contributor")
    artist_clean = re.sub(r"<[^>]+>", "", str(artist_raw)).strip()[:80]
    license_info = f"{license_short} (Author: {artist_clean})"

    target_urls = [u for u in [iinfo.get("thumburl"), iinfo.get("url")] if u]
    if not target_urls:
        return None

    # === FIX20: إعادة محاولة مع backoff + الرجوع للرابط الأصلي لو المصغّرة فشلت ===
    last_err = ""
    for attempt in range(3):
        for target_url in target_urls:
            try:
                r = requests.get(target_url, headers=headers, timeout=25)
                if r.status_code == 200 and len(r.content) > 8192:
                    original_sha1 = str(iinfo.get("sha1", "") or "").strip().lower()
                    return r.content, f"Wikimedia Commons ({title}, source {w}x{h})", license_info, original_sha1
                last_err = f"HTTP {r.status_code} ({len(r.content)} bytes) من {target_url.split('/')[2] if '//' in target_url else target_url}"
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {str(exc)[:90]}"
        if attempt < 2:
            time.sleep(3 * (attempt + 1))
    print(f"   ⚠️ تحميل «{title}» فشل بعد كل المحاولات — {last_err}")
    return None


def fetch_wikimedia_exact_titles(file_titles: List[str]) -> List[Tuple[bytes, str, str, str]]:
    if not file_titles:
        return []
    api_url = "https://commons.wikimedia.org/w/api.php"
    headers = {
        "User-Agent": "IslamicHistoryShortsQA/3.0 (https://commons.wikimedia.org; Historical Documentary)"
    }
    candidates = []
    for title in file_titles:
        params = {
            "action": "query",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "url|dimensions|mime|extmetadata|sha1",
            "iiurlwidth": 1920,
            "format": "json"
        }
        try:
            r = requests.get(api_url, params=params, headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            pages = r.json().get("query", {}).get("pages", {})
            for page_id, page_data in pages.items():
                if str(page_id) == "-1":
                    continue
                iinfo_list = page_data.get("imageinfo", [])
                if not iinfo_list:
                    continue
                dl = download_wikimedia_image_with_license(iinfo_list[0], page_data.get("title", title), headers)
                if dl:
                    candidates.append(dl)
        except Exception:
            continue
    return candidates


def fetch_wikimedia_candidates(query: str, max_results: int = 10, _retry: bool = False) -> List[Tuple[bytes, str, str, str]]:
    api_url = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,
        "gsrlimit": max_results,
        "prop": "imageinfo",
        "iiprop": "url|dimensions|mime|extmetadata|sha1",
        "iiurlwidth": 1920,
        "format": "json"
    }
    headers = {
        "User-Agent": "ForgottenManuscriptsFactory/3.1 (YouTube history channel; contact a7meda4raf1122@gmail.com) python-requests"
    }
    candidates = []
    # Retry the API call with backoff: Wikimedia throttles bursts from cloud IPs with
    # 429/503, and a single throttled call used to end the whole scene (run #46, #49).
    payload = None
    for attempt in range(4):
        try:
            r = requests.get(api_url, params=params, headers=headers, timeout=30)
            if r.status_code == 200:
                payload = r.json()
                break
            if r.status_code in (429, 500, 502, 503, 504):
                wait_s = 5 * (attempt + 1)
                retry_after = r.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait_s = min(int(retry_after), 30)
                print(f"   ⏳ Wikimedia أعاد {r.status_code} للاستعلام «{query}» - إعادة المحاولة بعد {wait_s} ث")
                time.sleep(wait_s)
                continue
            print(f"   ⚠️ Wikimedia رفض الاستعلام «{query}» بالرمز {r.status_code}")
            return candidates
        except Exception as exc:
            print(f"   ⚠️ خطأ شبكة في استعلام «{query}»: {str(exc)[:120]}")
            time.sleep(5 * (attempt + 1))
    if not payload:
        print(f"   ⚠️ لم يستجب Wikimedia للاستعلام «{query}» بعد كل المحاولات")
        return candidates
    pages = (payload.get("query") or {}).get("pages") or {}
    for _, page_data in pages.items():
        title = page_data.get("title", "Wikimedia_Image")
        iinfo_list = page_data.get("imageinfo", [])
        if not iinfo_list:
            continue
        try:
            dl = download_wikimedia_image_with_license(iinfo_list[0], title, headers)
        except Exception:
            dl = None
        if dl:
            candidates.append(dl)
    # === FIX20: لو كل التحميلات فشلت رغم وجود نتائج، محاولة تانية بعد مهلة (شبكة/حظر مؤقت) ===
    if not candidates and pages and not _retry:
        print(f"   🔁 كل تحميلات «{query}» فشلت ({len(pages)} نتيجة) — محاولة تانية بعد 20 ث")
        time.sleep(20)
        return fetch_wikimedia_candidates(query, max_results=max_results, _retry=True)
    return candidates


def upscale_and_grade_to_4k(pil_img: Image.Image) -> Image.Image:
    target_ratio = FINAL_WIDTH / float(FINAL_HEIGHT)
    src_w, src_h = pil_img.size
    src_ratio = src_w / float(src_h)

    if src_ratio > target_ratio:
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        cropped = pil_img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(src_w / target_ratio)
        top = (src_h - new_h) // 2
        cropped = pil_img.crop((0, top, src_w, top + new_h))

    upscaled = cropped.resize((FINAL_WIDTH, FINAL_HEIGHT), Image.Resampling.LANCZOS)
    upscaled = ImageEnhance.Contrast(upscaled).enhance(1.06)
    upscaled = ImageEnhance.Color(upscaled).enhance(1.05)
    upscaled = upscaled.filter(ImageFilter.UnsharpMask(radius=1.2, percent=65, threshold=4))
    return upscaled


def acquire_verified_scene_image(
    topic_id: str,
    scene_bp: Dict[str, Any],
    in_video_registry: Dict[str, Any],
    persistent_registry: Dict[str, Any],
    output_scene_path: str
) -> Dict[str, Any]:
    scene_num = scene_bp["scene_num"]
    is_night = scene_bp.get("is_night_scene", False)
    arabic_sentence = scene_bp["arabic_sentence"]
    shot_type = scene_bp["shot_type"]

    attempt_logs = []

    def try_register_candidate(raw_bytes: bytes, src_desc: str, license_str: str, label_prefix: str,
                               orig_sha1: str = "") -> Optional[Dict[str, Any]]:
        qa = validate_and_analyze_image_bytes(raw_bytes, is_night_scene=is_night)
        if not qa["valid"]:
            attempt_logs.append(f"{label_prefix} مرفوضة بصرياً: {qa['reason']}")
            return None

        is_dup, dup_reason = check_image_duplication(
            qa["sha256"], qa["dhash"], in_video_registry, persistent_registry, current_topic_prefix=topic_id
        )
        if is_dup:
            attempt_logs.append(f"{label_prefix} مكررة: {dup_reason}")
            return None

        final_4k_img = upscale_and_grade_to_4k(qa["pil_image"])
        final_4k_img.save(output_scene_path, format="JPEG", quality=95, subsampling=0)

        scene_key = f"{topic_id}_scene_{scene_num}"
        in_video_registry["sha256_to_scene"][qa["sha256"]] = scene_key
        in_video_registry["dhash_to_scene"][qa["dhash"]] = scene_key
        persistent_registry["sha256_to_scene"][qa["sha256"]] = scene_key
        persistent_registry["dhash_to_scene"][qa["dhash"]] = scene_key

        return {
            "scene_num": scene_num,
            "shot_type": shot_type,
            "arabic_sentence": arabic_sentence,
            "file_name": os.path.basename(output_scene_path),
            "source": src_desc,
            "license": license_str,
            "native_resolution": f"{qa['width']}x{qa['height']}",
            "output_resolution": f"{FINAL_WIDTH}x{FINAL_HEIGHT} (Upscaled from {qa['width']}x{qa['height']} via Lanczos + Mild UnsharpMask)",
            "file_integrity": "سليم (PIL Verified)",
            "sha256": qa["sha256"],
            "original_sha1": str(orig_sha1 or "").strip().lower(),
            "dhash": qa["dhash"],
            "uniqueness": dup_reason,
            "luma_mean": qa["luma_mean"],
            "luma_std": qa["luma_std"],
            "decision": "مقبول (Approved)",
            "attempt_history": attempt_logs
        }

    exact_candidates = fetch_wikimedia_exact_titles(scene_bp.get("wikimedia_exact_files", []))
    for raw_bytes, src_desc, lic, orig_sha1 in exact_candidates:
        accepted = try_register_candidate(raw_bytes, src_desc, lic, f"ملف موثق {src_desc}", orig_sha1)
        if accepted:
            return accepted

    for wiki_q in scene_bp.get("wikimedia_queries", []):
        candidates = fetch_wikimedia_candidates(wiki_q)
        if not candidates:
            attempt_logs.append(f"استعلام Wikimedia «{wiki_q}» لم يرجع صوراً مطابقة للأبعاد")
            continue
        for raw_bytes, src_desc, lic, orig_sha1 in candidates:
            accepted = try_register_candidate(raw_bytes, src_desc, lic, f"بحث Wikimedia {src_desc}", orig_sha1)
            if accepted:
                return accepted

    return {
        "scene_num": scene_num,
        "shot_type": shot_type,
        "arabic_sentence": arabic_sentence,
        "file_name": None,
        "source": "فشل الجلب من جميع المصادر",
        "license": "غير متوفر",
        "native_resolution": "0x0",
        "output_resolution": "0x0",
        "file_integrity": "غير متوفر",
        "sha256": "",
        "dhash": "",
        "uniqueness": "غير متوفر",
        "luma_mean": 0.0,
        "luma_std": 0.0,
        "decision": "مرفوض (Rejected - Halting Pipeline)",
        "attempt_history": attempt_logs
    }


# =========================================================================================
# 5. توليد التعليق الصوتي المضبوط (45-60s) وبناء كابشن ASS وبناء الوصف الموثق
# =========================================================================================
def generate_voiceover_and_get_duration(full_text: str, output_mp3: str) -> float:
    """
    توليد التعليق الصوتي العربي الفصيح عبر edge-tts مع ضمان ألا تتجاوز مدة الصوت 54 ثانية
    (أقل من دقيقة واحدة بصرامة ليتوافق مع YouTube Shorts السريع).
    """
    import shutil
    voice = "ar-SA-HamedNeural"
    raw_mp3 = output_mp3 + ".raw.mp3"
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+8%",
        "--pitch=-1Hz",
        "--text", full_text,
        "--write-media", raw_mp3
    ]
    _tts_last_err = None
    for _attempt in range(1, 5):
        try:
            _r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if _r.returncode == 0 and os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 2000:
                _tts_last_err = None
                break
            _tts_last_err = f"rc={_r.returncode} stderr={(_r.stderr or '')[-300:]}"
        except Exception as _e:
            _tts_last_err = repr(_e)
        print(f"   WARN edge-tts attempt {_attempt} failed: {_tts_last_err} - retrying")
        time.sleep(4 * _attempt)
    if _tts_last_err is not None:
        raise RuntimeError(f"edge-tts failed after 4 attempts: {_tts_last_err}")

    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        raw_mp3
    ]
    res = subprocess.run(probe_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    raw_dur = float(res.stdout.strip())

    TARGET_MIN_SEC = 45.0
    TARGET_MAX_SEC = 50.0
    TARGET_SEC = 47.5
    if raw_dur > TARGET_MAX_SEC or raw_dur < TARGET_MIN_SEC:
        tempo_factor = min(1.25, max(0.90, raw_dur / TARGET_SEC))
        tempo_cmd = [
            "ffmpeg", "-y", "-i", raw_mp3,
            "-filter:a", f"atempo={tempo_factor:.4f}",
            "-c:a", "libmp3lame", "-q:a", "2",
            output_mp3
        ]
        subprocess.run(tempo_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        import shutil
        norm_dur = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", output_mp3],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip())
        if norm_dur < TARGET_MIN_SEC:
            pad_cmd = [
                "ffmpeg", "-y", "-i", output_mp3,
                "-af", f"apad=pad_dur={TARGET_MIN_SEC + 1.0 - norm_dur:.2f}",
                "-c:a", "libmp3lame", "-q:a", "2",
                raw_mp3 + ".padded.mp3"
            ]
            subprocess.run(pad_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            shutil.move(raw_mp3 + ".padded.mp3", output_mp3)
    else:
        import shutil
        shutil.copyfile(raw_mp3, output_mp3)

    res_final = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", output_mp3],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    return float(res_final.stdout.strip())


def compute_proportional_scene_durations(scenes: List[Dict[str, Any]], total_duration: float) -> List[float]:
    word_counts = [max(4, len(s["arabic_sentence"].split())) for s in scenes]
    total_words = sum(word_counts)
    durations = [round((wc / float(total_words)) * total_duration, 3) for wc in word_counts]
    diff = total_duration - sum(durations)
    durations[-1] = round(durations[-1] + diff, 3)
    return durations


def format_ass_timestamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_synchronized_ass_subtitles(
    scenes: List[Dict[str, Any]],
    scene_durations: List[float],
    ass_path: str
) -> None:
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {FINAL_WIDTH}
PlayResY: {FINAL_HEIGHT}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans Arabic,112,&H0000E5FF,&H000000FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,8,4,2,140,140,480,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    current_time = 0.0

    for scene_bp, dur in zip(scenes, scene_durations):
        chunks = scene_bp.get("caption_chunks") or [scene_bp["arabic_sentence"]]
        chunk_weights = [max(1, len(c.split())) for c in chunks]
        total_w = sum(chunk_weights)
        sub_cursor = current_time

        for idx, (chunk_text, cw) in enumerate(zip(chunks, chunk_weights)):
            chunk_dur = (cw / float(total_w)) * dur
            start_t = sub_cursor
            end_t = (current_time + dur) if idx == len(chunks) - 1 else (sub_cursor + chunk_dur)
            sub_cursor = end_t

            start_str = format_ass_timestamp(start_t)
            end_str = format_ass_timestamp(end_t)
            clean_txt = chunk_text.replace("\n", " ").strip()
            lines.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{{\\fad(120,120)}}{clean_txt}")

        current_time += dur

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def build_documented_youtube_description(episode: Dict[str, Any], scene_qa_reports: List[Dict[str, Any]]) -> str:
    meta = episode["historical_metadata"]
    sources_str = "\n".join(f"• {src}" for src in meta["primary_and_secondary_sources"])
    visual_credits = "\n".join(
        f"• المشهد {r['scene_num']}: {r['source']} [{r.get('license', 'CC/Public Domain')}]"
        for r in scene_qa_reports if r.get("source")
    )
    desc = (
        f"{meta['event_name']} ({meta['historical_period']}).\n\n"
        f"📚 تدقيق تاريخي:\n{meta['historiographical_notes']}\n\n"
        f"📖 المصادر والمراجع التاريخية:\n{sources_str}\n\n"
        f"🖼️ إفصاح وتوثيق المصادر البصرية:\n{meta['visual_disclosure']}\n{visual_credits}\n\n"
        "الرسومات من تصميمنا. الصوت مولّد بالذكاء الاصطناعي.\n\n"
        + meta.get("hashtags", "#التاريخ_الإسلامي #مخطوطات_منسية #وثائقي #shorts")
    )
    return desc[:4900]


# =========================================================================================
# 6. الرندر السينمائي وفحص الفيديو النهائي والاتصال الموثق بـ YouTube API
# =========================================================================================

def generate_historical_documentary_sfx_track(duration_sec: float, num_scenes: int, out_wav: str):
    """
    توليد شريط موسيقي ومؤثرات صوتية تاريخية غنية وواضحة (Historical Documentary Soundscape):
    1. وسادة صوتية وتناغم أندلسي هادئ في الخلفية (Ambient Andalusian Pad).
    2. ضربات دفوف وطبول إيقاعية عميقة (Deep Acoustic Low War Drum Beats) كل 1.2 ثانية تعطي هيبة ووقاراً وثائقياً.
    3. مؤثر حركي سينمائي وانتقال صوتي ناعم (Cinematic Whoosh & Transition Texture) عند لحظة انتقال كل مشهد.
    4. رنين معدني أندلسي خافت ونغمات فولاذية دقيقة (Metallic Chime / Astrolabe & Sword Resonance).
    """
    sr = 24000
    n = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n, endpoint=False)

    pad = (
        0.045 * np.sin(2 * np.pi * 110.0 * t) +
        0.035 * np.sin(2 * np.pi * 164.81 * t) +
        0.025 * np.sin(2 * np.pi * 220.0 * t)
    ) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.12 * t))

    drum_track = np.zeros(n, dtype=np.float32)
    beat_step = 1.2
    for b_t in np.arange(0.3, duration_sec - 0.5, beat_step):
        b_idx = int(b_t * sr)
        d_len = min(int(0.55 * sr), n - b_idx)
        if d_len > 0:
            td = np.linspace(0, d_len / sr, d_len, endpoint=False)
            f_sweep = 120.0 * np.exp(-15.0 * td) + 45.0
            phase = 2 * np.pi * np.cumsum(f_sweep) / sr
            env = np.exp(-6.0 * td)
            drum_track[b_idx:b_idx + d_len] += (0.42 * np.sin(phase) + 0.15 * np.sin(2 * phase)) * env

    transition_track = np.zeros(n, dtype=np.float32)
    seg_dur = duration_sec / float(max(1, num_scenes))
    for s_idx in range(1, num_scenes):
        cut_t = s_idx * seg_dur
        c_idx = int(cut_t * sr)
        w_len = int(0.40 * sr)
        w_start = max(0, c_idx - w_len // 2)
        w_end = min(n, c_idx + w_len // 2)
        if w_end > w_start:
            raw_w = np.random.uniform(-1, 1, w_end - w_start)
            smooth_w = np.convolve(raw_w, np.ones(15) / 15.0, mode='same')
            transition_track[w_start:w_end] += 0.28 * smooth_w * np.hanning(w_end - w_start)

        m_len = min(int(0.7 * sr), n - c_idx)
        if m_len > 0:
            tm = np.linspace(0, m_len / sr, m_len, endpoint=False)
            chime = (0.16 * np.sin(2 * np.pi * 1480.0 * tm) + 0.09 * np.sin(2 * np.pi * 2960.0 * tm)) * np.exp(-5.0 * tm)
            transition_track[c_idx:c_idx + m_len] += chime

    combined = pad + drum_track + transition_track
    pcm = (np.clip(combined, -0.92, 0.92) * 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def render_scene_clip(
    image_path: str,
    clip_path: str,
    duration: float,
    scene_num: int
) -> bool:
    zoom_direction = "in" if scene_num % 2 == 1 else "out"
    if zoom_direction == "in":
        scale_expr = f"scale=2300:4088,crop={FINAL_WIDTH}:{FINAL_HEIGHT}:'(iw-ow)/2':'(ih-oh)/2'"
    else:
        scale_expr = f"scale=2260:4018,crop={FINAL_WIDTH}:{FINAL_HEIGHT}:'(iw-ow)/2':'(ih-oh)/2'"

    vf_chain = f"{scale_expr},fps={FINAL_FPS},format=yuv420p"

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-t", f"{duration:.3f}",
        "-i", image_path,
        "-vf", vf_chain,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-an",
        clip_path
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return res.returncode == 0 and os.path.exists(clip_path) and os.path.getsize(clip_path) > 10000


def verify_final_video_file(
    video_path: str,
    expected_duration: float,
    scenes: List[Dict[str, Any]],
    scene_durations: List[float]
) -> Dict[str, Any]:
    checks = {
        "file_exists_and_non_empty": False,
        "has_video_stream": False,
        "has_audio_stream": False,
        "duration_matches_audio": False,
        "duration_within_shorts_target_45_to_50s": False,
        "resolution_verified_2160x3840": False,
        "no_black_frames_in_any_scene": False,
        "measured_width": 0,
        "measured_height": 0,
        "measured_duration": 0.0,
        "scene_frame_luminance": {},
        "failed_scenes": [],
        "all_passed": False
    }

    if not os.path.exists(video_path) or os.path.getsize(video_path) < 100_000:
        return checks
    checks["file_exists_and_non_empty"] = True

    probe_cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,width,height:format=duration",
        "-of", "json",
        video_path
    ]
    res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        return checks

    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    for st in streams:
        if st.get("codec_type") == "video":
            checks["has_video_stream"] = True
            checks["measured_width"] = int(st.get("width", 0))
            checks["measured_height"] = int(st.get("height", 0))
        elif st.get("codec_type") == "audio":
            checks["has_audio_stream"] = True

    dur = float(info.get("format", {}).get("duration", 0.0))
    checks["measured_duration"] = round(dur, 2)
    checks["duration_matches_audio"] = abs(dur - expected_duration) <= 1.5
    checks["duration_within_shorts_target_45_to_50s"] = (44.5 <= dur <= 51.0)
    checks["resolution_verified_2160x3840"] = (
        checks["measured_width"] == FINAL_WIDTH and checks["measured_height"] == FINAL_HEIGHT
    )

    cursor = 0.0
    failed_scene_nums = []
    for scene_bp, s_dur in zip(scenes, scene_durations):
        s_num = scene_bp["scene_num"]
        mid_t = cursor + (s_dur * 0.5)
        cursor += s_dur

        frame_cmd = [
            "ffmpeg", "-v", "error",
            "-ss", f"{mid_t:.2f}",
            "-i", video_path,
            "-frames:v", "1",
            "-f", "image2pipe",
            "-vcodec", "png",
            "-"
        ]
        f_res = subprocess.run(frame_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if f_res.returncode != 0 or not f_res.stdout:
            failed_scene_nums.append(s_num)
            continue

        im = Image.open(io.BytesIO(f_res.stdout)).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        mean_val = round(float(np.mean(luma)), 2)
        std_val = round(float(np.std(luma)), 2)
        checks["scene_frame_luminance"][f"scene_{s_num}"] = {"luma_mean": mean_val, "luma_std": std_val}

        min_req = MIN_LUMA_NIGHT if scene_bp.get("is_night_scene") else MIN_LUMA_STANDARD
        if mean_val < min_req or std_val < 10.0:
            failed_scene_nums.append(s_num)

    checks["failed_scenes"] = failed_scene_nums
    checks["no_black_frames_in_any_scene"] = (len(failed_scene_nums) == 0)

    checks["all_passed"] = all([
        checks["file_exists_and_non_empty"],
        checks["has_video_stream"],
        checks["has_audio_stream"],
        checks["duration_matches_audio"],
        checks["duration_within_shorts_target_45_to_50s"],
        checks["resolution_verified_2160x3840"],
        checks["no_black_frames_in_any_scene"]
    ])
    return checks


def build_contact_sheet_from_rendered_video(
    video_path: str,
    scenes: List[Dict[str, Any]],
    scene_durations: List[float],
    output_contact_sheet: str
) -> None:
    """
    استخراج لقطات المشاهد العشرة من ملف الفيديو النهائي نفسه (بعد حرق الكابشن العربي)
    لتوفير دليل بصري قاطع على الصورة والكابشن معاً في لوحة واحدة.
    """
    thumb_w, thumb_h = 360, 640
    cols, rows = 5, 2
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (15, 15, 15))
    draw = ImageDraw.Draw(sheet)

    cursor = 0.0
    for idx, (scene_bp, s_dur) in enumerate(zip(scenes, scene_durations)):
        s_num = scene_bp["scene_num"]
        mid_t = cursor + (s_dur * 0.5)
        cursor += s_dur

        frame_cmd = [
            "ffmpeg", "-v", "error",
            "-ss", f"{mid_t:.2f}",
            "-i", video_path,
            "-frames:v", "1",
            "-f", "image2pipe",
            "-vcodec", "png",
            "-"
        ]
        f_res = subprocess.run(frame_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if f_res.returncode == 0 and f_res.stdout:
            im = Image.open(io.BytesIO(f_res.stdout)).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            c = idx % cols
            r = idx // cols
            x0, y0 = c * thumb_w, r * thumb_h
            sheet.paste(im, (x0, y0))
            draw.rectangle([x0 + 8, y0 + 8, x0 + 185, y0 + 48], fill=(0, 0, 0))
            draw.text((x0 + 14, y0 + 14), f"Scene {s_num} ({mid_t:.1f}s)", fill=(255, 215, 0))

    sheet.save(output_contact_sheet, format="JPEG", quality=92)


def backup_video_to_google_drive(video_path: str, topic_id: str) -> Dict[str, Any]:
    """نسخة احتياطية من الفيديو على Google Drive قبل الرفع، عشان مايضيعش لو رفع يوتيوب فشل."""
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request

        token_candidates = [
            os.environ.get("YOUTUBE_TOKEN_PATH", ""),
            os.path.join(DRIVE_ROOT, "token_manuscripts.json"),
            os.path.join(DRIVE_ROOT, "token.json")
        ]
        token_path = next((p for p in token_candidates if p and os.path.exists(p)), None)
        if not token_path:
            print("⚠️ نسخة Drive: ملف التوكن غير موجود، تم التخطي.")
            return {"backed_up": False, "reason": "no token file"}

        creds = Credentials.from_authorized_user_file(token_path)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        drive = build("drive", "v3", credentials=creds)
        folder_name = "Shorts_Bank_Manuscripts"
        q = "name='" + folder_name + "' and mimeType='application/vnd.google-apps.folder' and trashed=false"
        found = drive.files().list(q=q, spaces="drive", fields="files(id,name)").execute().get("files", [])
        if found:
            folder_id = found[0]["id"]
        else:
            folder_id = drive.files().create(
                body={"name": folder_name, "mimeType": "application/vnd.google-apps.folder"},
                fields="id"
            ).execute()["id"]

        media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
        created = drive.files().create(
            body={"name": os.path.basename(video_path), "parents": [folder_id]},
            media_body=media,
            fields="id,webViewLink"
        ).execute()
        print(f"✅ نسخة احتياطية على Google Drive: {created.get('webViewLink')}")
        return {"backed_up": True, "drive_file_id": created.get("id"), "drive_link": created.get("webViewLink")}
    except Exception as e:
        print(f"⚠️ تعذّر عمل نسخة احتياطية على Google Drive: {type(e).__name__}: {e}")
        return {"backed_up": False, "reason": f"{type(e).__name__}: {e}"}


def upload_and_verify_scheduled_youtube_video(
    video_path: str,
    title: str,
    description: str,
    target_day: date,
    local_cairo_iso: str,
    utc_publish_at_iso: str = None
) -> Dict[str, Any]:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    token_candidates = [
        os.environ.get("YOUTUBE_TOKEN_PATH", ""),
        os.path.join(DRIVE_ROOT, "token_manuscripts.json"),
        os.path.join(DRIVE_ROOT, "token.json")
    ]
    token_path = next((p for p in token_candidates if p and os.path.exists(p)), None)
    if not token_path:
        return {
            "uploaded": False,
            "verified": False,
            "reason": "لم يتم العثور على ملف token_manuscripts.json على Google Drive"
        }

    try:
        creds = Credentials.from_authorized_user_file(token_path)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())

        youtube = build("youtube", "v3", credentials=creds)
        body = {
            "snippet": {
                "title": title[:100],
                "description": description,
                "tags": ["التاريخ_الإسلامي", "مخطوطات_منسية", "الأندلس", "قرطبة", "وثائقي", "shorts"],
                "categoryId": "27"
            },
            "status": {
                "privacyStatus": "private",
                "selfDeclaredMadeForKids": False,
                **({"publishAt": utc_publish_at_iso} if utc_publish_at_iso else {})
            }
        }
        media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
        req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        insert_res = req.execute()

        vid_id = insert_res.get("id")
        returned_status = insert_res.get("status", {})
        returned_privacy = returned_status.get("privacyStatus")
        returned_publish_at = returned_status.get("publishAt")

        list_verified = False
        try:
            check_res = youtube.videos().list(part="status,snippet", id=vid_id).execute()
            items = check_res.get("items", [])
            if items:
                returned_privacy = items[0]["status"].get("privacyStatus", returned_privacy)
                returned_publish_at = items[0]["status"].get("publishAt", returned_publish_at)
                list_verified = True
        except Exception:
            pass

        is_verified = bool(vid_id and returned_privacy == "private" and (returned_publish_at or not utc_publish_at_iso))
        return {
            "uploaded": bool(vid_id),
            "verified": is_verified,
            "list_api_checked": list_verified,
            "video_id": vid_id,
            "video_url": f"https://youtube.com/shorts/{vid_id}" if vid_id else None,
            "target_date": target_day.isoformat(),
            "cairo_local_schedule": local_cairo_iso,
            "utc_publish_at_requested": utc_publish_at_iso,
            "utc_publish_at_confirmed": returned_publish_at,
            "privacy_status_confirmed": returned_privacy
        }
    except Exception as e:
        return {
            "uploaded": False,
            "verified": False,
            "reason": str(e)
        }


def update_production_and_analytics_dashboard(
    episode: Dict[str, Any],
    video_path: str,
    contact_sheet_path: str,
    qa_report_path: str,
    final_verification: Dict[str, Any],
    schedule_info: Dict[str, Any],
    scene_qa_reports: List[Dict[str, Any]]
) -> None:
    os.makedirs(os.path.dirname(SOURCES_REGISTRY_FILE), exist_ok=True)
    sources_reg = {}
    if os.path.exists(SOURCES_REGISTRY_FILE):
        try:
            with open(SOURCES_REGISTRY_FILE, "r", encoding="utf-8") as f:
                sources_reg = json.load(f)
        except Exception:
            sources_reg = {}

    sources_reg[episode["topic_id"]] = {
        "updated_at": datetime.now().isoformat(),
        "title": episode["title"],
        "historical_metadata": episode["historical_metadata"],
        "visual_sources": [
            {
                "scene_num": r["scene_num"],
                "source": r["source"],
                "license": r.get("license"),
                "sha256": r["sha256"],
                "dhash": r["dhash"]
            }
            for r in scene_qa_reports
        ]
    }
    with open(SOURCES_REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(sources_reg, f, ensure_ascii=False, indent=2)

    dashboard = {"episodes": []}
    if os.path.exists(ANALYTICS_JSON_FILE):
        try:
            with open(ANALYTICS_JSON_FILE, "r", encoding="utf-8") as f:
                dashboard = json.load(f)
                dashboard.setdefault("episodes", [])
        except Exception:
            dashboard = {"episodes": []}

    entry = {
        "timestamp": datetime.now().isoformat(),
        "mode": MODE,
        "topic_id": episode["topic_id"],
        "title": episode["title"],
        "historical_period": episode["historical_metadata"]["historical_period"],
        "video_file": video_path,
        "contact_sheet_file": contact_sheet_path,
        "qa_report_file": qa_report_path,
        "duration_sec": final_verification.get("measured_duration", 0.0),
        "resolution": f"{final_verification.get('measured_width', 0)}x{final_verification.get('measured_height', 0)}",
        "qa_all_passed": final_verification.get("all_passed", False),
        "youtube_uploaded": schedule_info.get("uploaded", False),
        "youtube_verified": schedule_info.get("verified", False),
        "youtube_url": schedule_info.get("video_url", ""),
        "scheduled_cairo_time": schedule_info.get("cairo_local_schedule", ""),
        "scheduled_utc_time": schedule_info.get("utc_publish_at_confirmed") or schedule_info.get("utc_publish_at_requested", ""),
        "views": 0,
        "likes": 0,
        "avg_view_duration_sec": None,
        "completion_rate_pct": None
    }
    dashboard["episodes"] = [e for e in dashboard["episodes"] if e.get("topic_id") != episode["topic_id"]]
    dashboard["episodes"].append(entry)

    with open(ANALYTICS_JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(dashboard, f, ensure_ascii=False, indent=2)

    fieldnames = [
        "timestamp", "mode", "topic_id", "title", "historical_period",
        "duration_sec", "resolution", "qa_all_passed",
        "youtube_uploaded", "youtube_verified", "youtube_url",
        "scheduled_cairo_time", "scheduled_utc_time", "views", "likes"
    ]
    with open(ANALYTICS_CSV_FILE, "w", encoding="utf-8-sig", newline="") as cf:
        writer = csv.DictWriter(cf, fieldnames=fieldnames)
        writer.writeheader()
        for ep_row in dashboard["episodes"]:
            writer.writerow({k: ep_row.get(k, "") for k in fieldnames})


# =========================================================================================
# 7. نقطة التشغيل الرئيسية (Main Execution Pipeline v3.0)
# =========================================================================================
def run_production_pipeline() -> int:
    ensure_environment()
    os.makedirs(TEST_LAB_DIR, exist_ok=True)
    os.makedirs(SCENES_CACHE_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)

    next_slots = get_next_available_schedule_dates(count=10)
    target_day, local_cairo_iso, utc_publish_at_iso = next_slots[0]

    print("=" * 92)
    print("🕌 مصنع التاريخ الإسلامي الموثق - الإصدار الإنتاجي (v3.0 Production)")
    print(f"⚙️ وضع التشغيل الحالي (MODE): {MODE}")
    print(f"📂 مجلد المخرجات والتقارير: {TEST_LAB_DIR}")
    print(f"📅 أول موعد نشر تالٍ متاح (بتوقيت مصر): {local_cairo_iso} (المقابل لـ {utc_publish_at_iso})")
    print("📅 جدول المواعيد العشرة المتتالية القادمة (مع مراعاة التوقيت الصيفي/الشتوي لمصر):")
    for idx_s, (s_day, s_loc, s_utc) in enumerate(next_slots, start=1):
        print(f"   [{idx_s:02d}] {s_day.isoformat()} -> القاهرة: {s_loc} | UTC: {s_utc}")
    print("=" * 92)

    persistent_registry = load_dedup_registry()
    in_video_registry = {"sha256_to_scene": {}, "dhash_to_scene": {}}

    ledger = load_schedule_ledger()
    uploaded_topics_map = ledger.get("uploaded_topics", {})

    # === FIX19: سجل محاولات الحلقات الفاشلة + حد أقصى للمحاولات ===
    _failed_path = os.path.join(TEST_LAB_DIR, "factory_failed_topics.json")
    try:
        _failed = json.load(open(_failed_path, encoding="utf-8")) if os.path.exists(_failed_path) else {}
    except Exception:
        _failed = {}
    _MAX_ATTEMPTS = int(os.environ.get("FACTORY_MAX_ATTEMPTS", "2"))

    # اختيار الحلقات من قائمة النشر المعتمدة فقط (VETTED_PUBLISH_QUEUE) بالترتيب،
    # مع استبعاد ما رُفع سابقاً في السجل الدائم وما هو مؤجل
    _episodes_by_id = {ep["topic_id"]: ep for ep in DOCUMENTED_HISTORICAL_EPISODES}
    candidate_episodes = [
        _episodes_by_id[_tid] for _tid in VETTED_PUBLISH_QUEUE
        if _tid in _episodes_by_id
        and _tid not in uploaded_topics_map
        and not _episodes_by_id[_tid].get("parked")
        and int((_failed.get(_tid) or {}).get("attempts", 0)) < _MAX_ATTEMPTS
    ]

    # فحص الأمان الصارم: منع التكرار وإعادة نشر أي محتوى قديم نهائياً
    if not candidate_episodes:
        print("🛑 تنبيه أمان إلزامي: قائمة النشر المعتمدة تحريرياً (VETTED_PUBLISH_QUEUE) فارغة أو استُهلكت بالكامل!")
        print("   منعاً للتكرار الصارم وعدم إعادة نشر أي موضوع قديم، تم إيقاف عملية الإنتاج التلقائي بأمان.")
        print("   لن يُنشر أي فيديو غير مُراجع. أضف حلقات جديدة إلى قائمة النشر المعتمدة بعد مراجعة صورها ومصادرها.")
        return 0

    # تحديد عدد الحلقات المطلوب إنتاجها بحسب وضع التشغيل (الدفعة اليومية: 5 فيديوهات يومياً)
    if MODE in ("DAILY_BATCH_5", "DAILY_BATCH_PROD"):
        batch_limit = 5
        target_episodes = candidate_episodes[:batch_limit]
    elif MODE in ("DAILY_BATCH_6", "DAILY_BATCH_10"):
        batch_limit = 6 if "6" in MODE else 10
        target_episodes = candidate_episodes[:batch_limit]
    else:
        target_episodes = candidate_episodes[:1]

    print(f"🎯 عدد الحلقات المجدولة للإنتاج في هذه الدورة ({MODE}): {len(target_episodes)} حلقة.")

    total_produced = 0
    total_uploaded = 0
    upload_failures = 0

    for ep_idx, episode in enumerate(target_episodes):
        topic_id = episode["topic_id"]
        scenes = episode["scenes"]
        _episode_failed = False
        scene_qa_reports = []
        verified_scene_paths = {}
    
        # حجز موعد النشر التلقائي التالي لهذا الفيديو بتوقيت مصر
        current_slots = get_next_available_schedule_dates(count=len(target_episodes))
        slot_day, slot_local_cairo, slot_utc_publish = current_slots[min(ep_idx, len(current_slots) - 1)]
    
        print(f"\n📚 الحلقة التاريخية قيد الإنتاج: {episode['title']}")
        print(f"🏛️ الحقبة التاريخية: {episode['historical_metadata']['historical_period']}")
        print(f"📖 عدد المصادر التاريخية الموثقة: {len(episode['historical_metadata']['primary_and_secondary_sources'])}")
    
        for scene_bp in scenes:
            s_num = scene_bp["scene_num"]
            print(f"\n🔍 [المشهد {s_num:02d}/10] جاري جلب وفحص: {scene_bp['shot_type']}...")
            print(f"   🗣️ الجملة: «{scene_bp['arabic_sentence']}»")
    
            out_img_path = os.path.join(SCENES_CACHE_DIR, f"{topic_id}_scene_{s_num:02d}_4k.jpg")
            qa_entry = acquire_verified_scene_image(
                topic_id=topic_id,
                scene_bp=scene_bp,
                in_video_registry=in_video_registry,
                persistent_registry=persistent_registry,
                output_scene_path=out_img_path
            )
            scene_qa_reports.append(qa_entry)
    
            if qa_entry["decision"].startswith("مرفوض"):
                print(f"❌ توقف الإنتاج في المشهد {s_num}: تعذر توفير صورة تاريخية تجتاز شروط الجودة!")
                for log_line in qa_entry["attempt_history"]:
                    print(f"   - {log_line}")
                report_file = os.path.join(REPORTS_DIR, f"QA_Report_FAILED_{topic_id}.json")
                with open(report_file, "w", encoding="utf-8") as f:
                    json.dump({"status": "ABORTED", "failed_scene": s_num, "scenes": scene_qa_reports}, f, ensure_ascii=False, indent=2)
                _rec = _failed.setdefault(topic_id, {"attempts": 0})
                _rec["attempts"] = int(_rec.get("attempts", 0)) + 1
                _rec["last_failed_at"] = datetime.now().isoformat()
                _rec["failed_scene"] = s_num
                _rec["reason"] = (qa_entry.get("attempt_history") or [""])[-1][:300]
                try:
                    with open(_failed_path, "w", encoding="utf-8") as f:
                        json.dump(_failed, f, ensure_ascii=False, indent=2)
                except Exception as _e:
                    print(f"   ⚠️ تعذر تحديث سجل المحاولات: {_e}")
                if _rec["attempts"] >= _MAX_ATTEMPTS:
                    print(f"   🚫 الحلقة وصلت الحد الأقصى ({_MAX_ATTEMPTS} محاولات) — هتتخطى في الرنات الجاية لحد ما مصادر صورها تتصحح.")
                print(f"   ↪️ الرن هينتقل للحلقة اللي بعدها بدل إلغاء الدفعة.")
                _episode_failed = True
                break
    
            verified_scene_paths[s_num] = out_img_path
            print(f"   ✅ القرار: {qa_entry['decision']} | المصدر: {qa_entry['source']}")
            print(f"   📜 الترخيص: {qa_entry['license']}")
            print(f"   📊 الأبعاد الأصلية: {qa_entry['native_resolution']} -> النهائية: {qa_entry['output_resolution']}")
            print(f"   💡 السطوع: {qa_entry['luma_mean']} | التباين (Std): {qa_entry['luma_std']} | dHash: {qa_entry['dhash']}")
    
        if _episode_failed:
            continue

        # === FIX14: بوابة الصور قبل الرندر (ترفض العناصر الحديثة وتشترط اعتماد كل صورة) ===
        if not pre_render_image_gate(topic_id, scene_qa_reports, verified_scene_paths):
            return 0

        print("\n🎙️ جاري توليد التعليق الصوتي العربي الموثق وحساب التوقيت النسبي للمشاهد (المستهدف 45-60 ثانية)...")
        full_narration = " ".join(s["arabic_sentence"] for s in scenes)
        vo_mp3_path = os.path.join(SCENES_CACHE_DIR, f"{topic_id}_narration.mp3")
        total_audio_dur = generate_voiceover_and_get_duration(full_narration, vo_mp3_path)
        scene_durations = compute_proportional_scene_durations(scenes, total_audio_dur)
        print(f"   ⏱️ مدة التعليق الصوتي الكلية: {total_audio_dur:.2f} ثانية")
    
        ass_path = os.path.join(SCENES_CACHE_DIR, f"{topic_id}_captions.ass")
        build_synchronized_ass_subtitles(scenes, scene_durations, ass_path)
    
        print("\n🎬 جاري رندر المشاهد العشرة بدقة 2160x3840...")
        clip_files = []
        for scene_bp, s_dur in zip(scenes, scene_durations):
            s_num = scene_bp["scene_num"]
            clip_p = os.path.join(SCENES_CACHE_DIR, f"{topic_id}_clip_{s_num:02d}.mp4")
            ok = render_scene_clip(verified_scene_paths[s_num], clip_p, s_dur, s_num)
            if not ok:
                print(f"❌ فشل رندر مقطع المشهد {s_num} عبر FFmpeg!")
                return 1
            clip_files.append(clip_p)
    
        concat_list_path = os.path.join(SCENES_CACHE_DIR, f"{topic_id}_concat.txt")
        with open(concat_list_path, "w", encoding="utf-8") as f:
            for cp in clip_files:
                f.write(f"file '{cp}'\n")
    
        final_video_path = os.path.join(TEST_LAB_DIR, f"Islamic_Short_{topic_id}_4K.mp4")
        ass_escaped = ass_path.replace("\\", "/").replace(":", "\\:")
    
        # رندر الفيديو النهائي بصوت نقي ونظيف تماماً بدون أي صفير أو طنين أو مؤثرات اصطناعية بين المشاهد
        final_cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", concat_list_path,
            "-i", vo_mp3_path,
            "-filter_complex",
            (
                f"[0:v]ass='{ass_escaped}'[vout];"
                f"[1:a]highpass=f=75,equalizer=f=3200:t=q:w=1.2:g=2.5,acompressor=threshold=-16dB:ratio=2.5:attack=10:release=120:makeup=2[aout]"
            ),
            "-map", "[vout]",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", f"{total_audio_dur:.3f}",
            final_video_path
        ]
        res = subprocess.run(final_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            print(f"❌ فشل الدمج النهائي في FFmpeg:\n{res.stderr[-600:]}")
            return 1
    
        contact_sheet_path = os.path.join(REPORTS_DIR, f"Contact_Sheet_{topic_id}.jpg")
        build_contact_sheet_from_rendered_video(final_video_path, scenes, scene_durations, contact_sheet_path)
        print(f"\n🖼️ تم إنشاء لوحة معاينة المشاهد العشرة مع الكابشن من الفيديو النهائي: {contact_sheet_path}")
    
        print("\n🔬 جاري تشغيل الفحص الهندسي النهائي على ملف الفيديو المنتج...")
        final_verification = verify_final_video_file(
            video_path=final_video_path,
            expected_duration=total_audio_dur,
            scenes=scenes,
            scene_durations=scene_durations
        )
    
        drive_backup = backup_video_to_google_drive(final_video_path, topic_id)

        documented_desc = build_documented_youtube_description(episode, scene_qa_reports)
        schedule_info = {
            "uploaded": False,
            "verified": False,
            "mode": MODE,
            "target_date": slot_day.isoformat(),
            "cairo_local_schedule": slot_local_cairo,
            "utc_publish_at_requested": slot_utc_publish,
            "note": "تم إيقاف الرفع في المرحلة الأولى (SINGLE_TEST) حتى مراجعة الفيديو التجريبي الجديد والموافقة على اختبار الرفع."
        }
    
        _qa_gate_on = os.environ.get("QA_GATE", "1").strip() != "0"
        _qa_approved = True
        if _qa_gate_on:
            _approve_path = os.path.join(REPORTS_DIR, f"APPROVED_{topic_id}.txt")
            _qa_approved = os.path.exists(_approve_path)
            if not _qa_approved:
                print(f"\n🚦 بوابة الفحص البصري: الفيديو ولوحة المعاينة جاهزين ({contact_sheet_path}) — الرفع متوقف لحد الاعتماد البصري. اعتمد بإنشاء الملف: {_approve_path}")

        # === FIX18: منع الجدولة لو سطر الإفصاح الصوتي مش موجود في الوصف ===
        _DISCLOSURE = "الرسومات من تصميمنا. الصوت مولّد بالذكاء الاصطناعي"
        _disclosure_ok = _DISCLOSURE in documented_desc
        if not _disclosure_ok:
            print("\n🛑 سطر الإفصاح الصوتي («الرسومات من تصميمنا. الصوت مولّد بالذكاء الاصطناعي») مش موجود في الوصف — الرفع والجدولة متوقفين.")

        _dry_run = os.environ.get("FACTORY_DRY_RUN", "0").strip() == "1"
        _can_upload = _disclosure_ok and final_verification["all_passed"] and MODE in ("SINGLE_UPLOAD_TEST", "DAILY_BATCH_5", "DAILY_BATCH_PROD", "DAILY_BATCH_6", "DAILY_BATCH_10")
        if _dry_run:
            print("\n🧪 DRY RUN: تم تخطي الرفع بالكامل (مفيش فيديو حقيقي اترفع). الفيديو والوصف ولوحة المعاينة جاهزين للمراجعة.")
        elif _can_upload:
            _publish_at = slot_utc_publish if _qa_approved else None
            if _publish_at:
                print(f"\n📤 جاري رفع وجدولة الفيديو على يوتيوب لموعد: {slot_local_cairo}...")
            else:
                print("\n📤 جاري رفع الفيديو كمسودة خاصة (بدون جدولة) لحد الاعتماد البصري...")
            schedule_info = upload_and_verify_scheduled_youtube_video(
                video_path=final_video_path,
                title=episode["title"],
                description=documented_desc,
                target_day=slot_day,
                local_cairo_iso=slot_local_cairo,
                utc_publish_at_iso=_publish_at
            )
            if schedule_info.get("verified") and _publish_at:
                total_uploaded += 1
                ledger = load_schedule_ledger()
                ledger["scheduled_slots"][slot_day.isoformat()] = schedule_info
                ledger["uploaded_topics"][topic_id] = schedule_info
                ledger["last_scheduled_date"] = slot_day.isoformat()
                save_schedule_ledger(ledger)
                print(f"   ✅ تم التحقق الفعلي من الرفع والجدولة! الرابط: {schedule_info['video_url']}")
            elif schedule_info.get("verified"):
                ledger = load_schedule_ledger()
                ledger.setdefault("draft_uploads", {})[topic_id] = schedule_info
                save_schedule_ledger(ledger)
                print(f"   📝 مسودة خاصة بدون جدولة: {schedule_info.get('video_url')} — في انتظار الاعتماد البصري قبل الجدولة.")
            else:
                print(f"   ⚠️ لم يكتمل الرفع/التحقق: {schedule_info.get('reason')}")
                upload_failures += 1
    
        report_json_path = os.path.join(REPORTS_DIR, f"QA_Report_{topic_id}.json")
        full_qa_report = {
            "timestamp": datetime.now().isoformat(),
            "mode": MODE,
            "topic_id": topic_id,
            "title": episode["title"],
            "historical_metadata": episode["historical_metadata"],
            "documented_youtube_description": documented_desc,
            "video_file": final_video_path,
            "contact_sheet_file": contact_sheet_path,
            "next_10_cairo_schedule_slots": [
                {"date": d.isoformat(), "cairo_local": loc, "utc": u} for d, loc, u in next_slots
            ],
            "schedule_execution_result": schedule_info,
            "final_verification_10_points": final_verification,
            "scenes_qa_table": scene_qa_reports
        }
        with open(report_json_path, "w", encoding="utf-8") as f:
            json.dump(full_qa_report, f, ensure_ascii=False, indent=2)
    
        if not final_verification["all_passed"]:
            print(f"❌ فشل الفيديو النهائي في اجتياز بوابة الجودة النهائية! راجع التقرير: {report_json_path}")
            return 1
    
        save_dedup_registry(persistent_registry)
        total_produced += 1
        update_production_and_analytics_dashboard(
            episode=episode,
            video_path=final_video_path,
            contact_sheet_path=contact_sheet_path,
            qa_report_path=report_json_path,
            final_verification=final_verification,
            schedule_info=schedule_info,
            scene_qa_reports=scene_qa_reports
        )

    print("=" * 92)
    print(f"✅ اكتملت دورة المصنع بنجاح! تم إنتاج ({total_produced}) فيديو وتوثيقها بالكامل.")
    if MODE in ("SINGLE_UPLOAD_TEST", "DAILY_BATCH_5", "DAILY_BATCH_PROD", "DAILY_BATCH_6", "DAILY_BATCH_10"):
        print(f"🚀 إجمالي الفيديوهات المرفوعة والمجدولة رسمياً: ({total_uploaded}) فيديو.")
    print(f"📊 لوحة المتابعة والتحليلات الدائمة: {ANALYTICS_CSV_FILE}")
    print("=" * 92)
    if MODE in ("SINGLE_UPLOAD_TEST", "DAILY_BATCH_5", "DAILY_BATCH_PROD", "DAILY_BATCH_6", "DAILY_BATCH_10") and upload_failures > 0:
        print("=" * 92)
        print(f"❌ فشل رفع ({upload_failures}) فيديو إلى يوتيوب. الدورة لا تُعدّ ناجحة، والمواعيد لم تُحجز.")
        print("   السبب الأرجح: YOUTUBE_TOKEN_JSON منتهي أو غير صالح. لا يُجدَّد تلقائياً - يحتاج موافقة صاحب الحساب.")
        print("=" * 92)
        return 1
    if total_produced == 0:
        print("=" * 92)
        print(f"❌ الدورة لم تنتج أي فيديو (0 من {len(target_episodes)}) — الرن يُعدّ فاشلاً ولازم يظهر أحمر.")
        print("   راجع سجل المحاولات: Islamic_Shorts_Test_Lab/factory_failed_topics.json وتقارير qa_reports/QA_Report_FAILED_*.json")
        print("=" * 92)
        return 1
    return 0



# ===== PATCH 2026-12-08: sagrajas scenes/hashtags (scene 4 pulled a modern portrait) =====
try:
    _SAGRAJAS_HASHTAGS = ("#التاريخ_الإسلامي #مخطوطات_منسية #معركة_الزلاقة #المرابطون "
                          "#الأندلس #يوسف_بن_تاشفين #وثائقي #short #viral #fyp")
    for _ep in DOCUMENTED_HISTORICAL_EPISODES:
        if _ep.get("topic_id") == "sagrajas_zallaqa_1086":
            _md = _ep.setdefault("historical_metadata", {})
            _md.setdefault("hashtags", _SAGRAJAS_HASHTAGS)
            for _sc in _ep.get("scenes", []):
                if _sc.get("scene_num") == 4:
                    _sc["wikimedia_exact_files"] = ["File:Badajoz - Walls and tower of the Alcazaba.jpg"]
                    _sc["wikimedia_queries"] = ["Alcazaba Badajoz walls", "Badajoz Alcazaba tower"]
                if _sc.get("scene_num") == 1:
                    _sc["wikimedia_exact_files"] = ["File:Puerta Nueva de Bisagra, Toledo.jpg"]
                    _sc["wikimedia_queries"] = ["Puerta de Bisagra Toledo", "Toledo city walls"]
                if _sc.get("scene_num") == 9:
                    _sc["wikimedia_exact_files"] = ["File:B Osma 85v.jpg"]
                    _sc["wikimedia_queries"] = ["medieval manuscript page battle", "Arabic manuscript page"]
except Exception as _patch_err:
    print("PATCH WARNING:", _patch_err)


# === FIX12: تطبيق تبديل المشاهد 1 و 9 قبل تشغيل الپايبلاين (البلوك القديم كان متأخراً بعد الرندر) ===
try:
    _FIX12 = {
        "sagrajas_zallaqa_1086": {
            1: ["File:Puerta Nueva de Bisagra, Toledo.jpg"],
            9: ["File:B Osma 85v.jpg"],
            10: ["File:الأندلس في عام 1086.png"],
        }
    }
    for _ep in DOCUMENTED_HISTORICAL_EPISODES:
        _tid = _ep.get("topic_id")
        if _tid in _FIX12:
            for _sc in _ep.get("scenes", []):
                _n = int(_sc.get("scene_num", _sc.get("scene_number", 0)) or 0)
                if _n in _FIX12[_tid]:
                    _sc["wikimedia_exact_files"] = _FIX12[_tid][_n]
                    _sc["wikimedia_queries"] = []
            print(f"[FIX12] patched scenes for {_tid}: " + ", ".join(f"{k}={v[0]}" for k, v in sorted(_FIX12[_tid].items())))
except Exception as _e:
    print(f"[FIX12] patch skipped: {_e}")


# === FIX21 (2026-12-17): تثبيت ملفات كومنز للمشاهد اللي فشلت استعلاماتها ===
try:
    _FIX21 = {
        "kairouan_great_mosque_670": {
            5: ["File:Great Mosque of Kairouan minaret view 01.jpg"],
        },
        "al_zahiriyya_damascus_library_1277": {
            1: ["File:Damascus Al-Salihiyah - Madrasa Maridaniye 4783.jpg"],
        },
    }
    for _ep in DOCUMENTED_HISTORICAL_EPISODES:
        _tid = _ep.get("topic_id")
        if _tid in _FIX21:
            for _sc in _ep.get("scenes", []):
                _n = int(_sc.get("scene_num", _sc.get("scene_number", 0)) or 0)
                if _n in _FIX21[_tid]:
                    _sc["wikimedia_exact_files"] = _FIX21[_tid][_n]
            print(f"[FIX21] pinned exact Commons files for {_tid}: " + ", ".join(f"{k}={v[0]}" for k, v in sorted(_FIX21[_tid].items())))
except Exception as _e:
    print(f"[FIX21] patch skipped: {_e}")


# === FIX14: فلتر العناصر الحديثة + بوابة اعتماد الصور قبل الرندر ===
MODERN_CUE_PATTERNS = [
    r"stair", r"escalat", r"elevator", r"\blift\b", r"cctv", r"camera", r"cámara",
    r"surveillance", r"antenna", r"antena", r"satellite", r"street ?light",
    r"lamp ?post", r"billboard", r"traffic sign", r"signage", r"parking",
    r"car park", r"glass", r"modern", r"wheelchair", r"air ?condition",
    r"bus stop", r"railway", r"asphalt", r"supermarket", r"handrail", r"railing",
]


def _scene_image_modern_cues(source_text: str) -> List[str]:
    low = (source_text or "").lower()
    return [p for p in MODERN_CUE_PATTERNS if re.search(p, low)]


def build_scene_preview_sheet(topic_id: str, scene_qa_reports: List[Dict[str, Any]],
                              verified_scene_paths: Dict[int, str]) -> str:
    tw, th = 360, 640
    cols, rows = 5, 2
    sheet = Image.new("RGB", (tw * cols, th * rows), (15, 15, 15))
    draw = ImageDraw.Draw(sheet)
    for q in scene_qa_reports:
        n = q.get("scene_num")
        p = verified_scene_paths.get(n)
        if not p or not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB").resize((tw, th))
        c = (int(n) - 1) % cols
        r = (int(n) - 1) // cols
        sheet.paste(im, (c * tw, r * th))
        draw.rectangle([c * tw, r * th, c * tw + 96, r * th + 24], fill=(0, 0, 0))
        draw.text((c * tw + 5, r * th + 6), f"Scene {n}", fill=(255, 215, 0))
    out = os.path.join(REPORTS_DIR, f"PREVIEW_scenes_{topic_id}.jpg")
    sheet.save(out, quality=88)
    print(f"🖼️ لوحة معاينة الصور (قبل أي رندر): {out}")
    return out


def pre_render_image_gate(topic_id: str, scene_qa_reports: List[Dict[str, Any]],
                          verified_scene_paths: Dict[int, str]) -> bool:
    """بوابة قبل الرندر: ترفض الصور ذات الدلائل الحديثة وتشترط اعتمادًا بصريًا مسجلاً لكل صورة."""
    strict = os.environ.get("IMAGE_APPROVAL", "strict").strip().lower() != "off"
    blocked: List[tuple] = []
    for q in scene_qa_reports:
        hits = _scene_image_modern_cues(q.get("source", ""))
        if hits:
            blocked.append((q.get("scene_num"), "دلائل عناصر حديثة: " + ",".join(hits), q.get("source", "")))
    try:
        build_scene_preview_sheet(topic_id, scene_qa_reports, verified_scene_paths)
    except Exception as _e:
        print(f"⚠️ تعذر بناء لوحة معاينة الصور: {_e}")
    appr_path = os.path.join(REPORTS_DIR, "approved_scene_images.json")
    approved: Dict[str, Any] = {}
    if os.path.exists(appr_path):
        try:
            with open(appr_path, encoding="utf-8") as f:
                approved = json.load(f)
        except Exception:
            approved = {}
    if strict:
        # أساس البوابة: بصمة الملف الأصلي على كومنز (sha1) وليس بصمة المصغّرة 1920،
        # لأن كومنز يعيد توليد المصغّرات من غير إنذار فتتغير البصمة على صورة معتمدة.
        file_sha1_map = approved.get("_file_sha1") if isinstance(approved.get("_file_sha1"), dict) else {}
        for q in scene_qa_reports:
            src = q.get("source", "")
            orig_sha1 = str(q.get("original_sha1", "") or "").strip().lower()
            if not orig_sha1:
                m = re.match(r"^Wikimedia Commons \((File:.*), source \d+x\d+\)$", src or "")
                if m:
                    orig_sha1 = str(file_sha1_map.get(m.group(1), "") or "").strip().lower()
            if orig_sha1 and ("orig:" + orig_sha1) in approved:
                continue
            if q.get("sha256") in approved:
                continue  # اعتماد قديم محفوظ ببصمة المصغّرة
            reason = "الصورة غير معتمدة بصريًا (بصمة الملف الأصلي مش في approved_scene_images.json)"
            if not orig_sha1:
                reason = "تعذر التحقق من بصمة الملف الأصلي للصورة (مش في approved_scene_images.json)"
            blocked.append((q.get("scene_num"), reason, src))
    if blocked:
        _modern_hits = [b for b in blocked if "دلائل عناصر حديثة" in b[1]]
        _mode_gate = os.environ.get("IMAGE_APPROVAL", "soft").strip().lower()
        _hard_block = bool(_modern_hits) and _mode_gate not in ("off", "soft")
        print("\n" + ("🛑 بوابة الصور قبل الرندر: الإنتاج متوقف قبل أي رندر أو رفع." if _hard_block else "⚠️ بوابة الصور قبل الرندر: فيه صور محتاجة مراجعة بشرية — الرن هيكمل، والرفع هيكون مسودة خاصة."))
        for s, reason, src in blocked:
            print(f"   - المشهد {s}: {reason} | {src}")
        print(f"   راجع: {os.path.join(REPORTS_DIR, f'PREVIEW_scenes_{topic_id}.jpg')}")
        print(f"   الاعتماد: أضف بصمة الملف الأصلي (orig:sha1) لكل صورة إلى {appr_path}")
        rep = os.path.join(REPORTS_DIR, f"PREVIEW_BLOCKED_{topic_id}.json")
        with open(rep, "w", encoding="utf-8") as f:
            json.dump({
                "status": ("BLOCKED_BEFORE_RENDER" if _hard_block else "NEEDS_HUMAN_REVIEW"),
                "topic_id": topic_id,
                "blocked": [{"scene": s, "reason": r, "source": src} for s, r, src in blocked],
                "scenes": scene_qa_reports,
            }, f, ensure_ascii=False, indent=2)
        return (not _hard_block)
    print("\n✅ بوابة الصور قبل الرندر: كل الصور معتمدة وخالية من العناصر الحديثة.")
    return True

if __name__ == "__main__":
    sys.exit(run_production_pipeline())
