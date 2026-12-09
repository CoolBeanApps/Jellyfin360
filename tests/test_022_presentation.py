"""Presentation contracts that catch clipping, stale branding, and legacy routes."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as E
from PIL import Image

R = Path(__file__).resolve().parents[1]
S = R / "skins/PM3.HD"


class Presentation022Tests(unittest.TestCase):
    def test_detail_art_is_episode_specific_and_feathers_to_the_base(self):
        xml = E.parse(S / "Home.xml")
        hero = xml.find('.//control[@id="1341"]')
        art = hero.find('control[texture="$INFO[Window(Home).Property(jf.detailart)]"]')
        self.assertEqual(art.find('texture').get('diffuse'), 'jf-detail-fade.png')
        self.assertEqual(float(art.findtext('width')) / float(art.findtext('height')), 16 / 9)
        mask = Image.open(S / 'media/jf-detail-fade.png')
        self.assertEqual(mask.getpixel((0, 100))[3], 0)
        self.assertEqual(mask.getpixel((700, 467))[3], 0)
        self.assertEqual(mask.getpixel((700, 100))[3], 255)
        self.assertTrue(0 < mask.getpixel((180, 100))[3] < 255)
        self.assertFalse(any(c.findtext('texture') == 'jf-panel.png' for c in xml.find('.//control[@id="1900"]').findall('control')))

    def test_logos_replace_titles_without_distortion_and_keep_text_fallbacks(self):
        for file, keys in [('Home.xml', [('herotitle', 'herologo'), ('title', 'detaillogo')]),
                           ('JellyfinControls.xml', [('playtitle', 'playlogo')]),
                           ('JellyfinArtwork.xml', [('artAtitle', 'artAlogo'), ('artBtitle', 'artBlogo')])]:
            xml = E.parse(S / file)
            for title, logo in keys:
                value = '$INFO[Window(Home).Property(jf.' + title + ')]'
                label = xml.find('.//control[label="' + value + '"]')
                self.assertIn('IsEmpty(Window(Home).Property(jf.' + logo + '))', label.findtext('visible'))
                im = xml.find('.//control[texture="$INFO[Window(Home).Property(jf.' + logo + ')]"]')
                self.assertEqual(im.findtext('aspectratio'), 'keep')
                self.assertEqual(im.find('aspectratio').get('align'), 'left')
        player = E.parse(S / 'JellyfinControls.xml')
        self.assertIsNone(player.find('.//control[@id="7"]'))
        self.assertIsNotNone(player.find('.//control[texture="jf-icon-waveform.png"]'))
        self.assertIsNotNone(E.parse(S / 'JellyfinMusic.xml').find('.//control[@id="25"]'))

    def test_recommendation_posters_match_the_home_movie_shelf(self):
        xml = E.parse(S / 'Home.xml')
        for layout in ['itemlayout', 'focusedlayout']:
            cards = [xml.find('.//control[@id="%s"]/%s/control[texture="$INFO[ListItem.Thumb]"]' % (id, layout)) for id in [602, 1337]]
            self.assertEqual([(c.findtext('width'), c.findtext('height')) for c in cards], [('136', '204')] * 2)

    def test_settings_are_unboxed_and_native_settings_cannot_be_opened(self):
        xml = E.parse(S / 'Home.xml')
        panel = xml.find('.//control[@id="1400"]')
        controls = xml.find('controls').findall('control')
        shade = xml.find('./controls/control/texture[@colordiffuse="e6000000"]/..')
        backdrop = xml.find('./controls/control[texture="$INFO[Window(Home).Property(jf.backdrop)]"]')
        self.assertLess(controls.index(backdrop), controls.index(shade))
        self.assertLess(controls.index(shade), controls.index(panel))
        self.assertEqual(shade.findtext('texture'), 'jf-white.png')
        self.assertEqual((shade.findtext('width'), shade.findtext('height')), ('1280', '720'))
        self.assertEqual(shade.findtext('visible'),
                         'StringCompare(Window(Home).Property(jf.mode),settings) | '
                         'StringCompare(Window(Home).Property(jf.mode),updates)')
        self.assertIsNone(panel.find('.//control[@id="1405"]'))
        for b in panel.findall('.//control[@type="button"]'):
            self.assertEqual(b.findtext('texturenofocus'), 'jf-clear.png')
        native = (R / 'xbmc360/guilib/windows/GUIWindowHome.cpp').read_text()
        self.assertNotIn('ActivateWindow(WINDOW_SETTINGS_MENU)', native)
        self.assertIn('Prop("jf.buildlabel",JF360_VERSION', native)
        self.assertNotIn('0.16.0-dev.1', (S / 'Home.xml').read_text())
        app = (R / 'xbmc360/Application.cpp').read_text()
        self.assertLess(app.index('g_settings.Load()'), app.index('SetString("screensaver.mode", "None")'))
        self.assertIn('SetInt("screensaver.time", 60)', app)
        self.assertNotIn('Jellyfin360 Direct ', app)
