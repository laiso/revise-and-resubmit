"""Run with: python3 -m unittest discover -s tests (from the skill directory)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import feed
import language


class LanguageTests(unittest.TestCase):
    def test_english_snapshot(self):
        fixture = json.loads(Path(__file__).with_name('english_baseline.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            draft = Path(directory) / 'draft.md'
            draft.write_text(fixture['draft'])
            self.assertEqual(feed.chunk(fixture['draft']), fixture['chunks'])

    def test_japanese_sentences(self):
        self.assertEqual(language.ja_sentences('未確認です。価格は3.14ドルです。'),
                         ['未確認です。', '価格は3.14ドルです。'])

    def test_japanese_chunk_preservation(self):
        draft = '文章です。' * 1000 + 'あ' * 2000
        chunks = feed.chunk(draft, 'ja')
        self.assertEqual(''.join(chunks), draft)
        self.assertGreater(len(chunks), 1)
        self.assertLessEqual(max(map(len, chunks)), 700)
        self.assertIn('characters remain', feed.chunk_header(0, chunks, 'ja'))

    def test_opening_does_not_reveal_later_explanation(self):
        draft = '# 題名\n\n製品でv1を廃止する。これは利用者の作業例だ。担当を分ける。結果を集める。'
        chunks = feed.chunk(draft, 'ja')
        self.assertEqual(chunks[0], '# 題名\n\n製品でv1を廃止する。')
        self.assertEqual(chunks[1], 'これは利用者の作業例だ。')
        self.assertEqual(chunks[2], '担当を分ける。')
        self.assertEqual(chunks[3], '結果を集める。')

    def test_code_block_is_one_chunk(self):
        code = '```python\nx = 1. y = 2.\n\nprint(x)\n```'
        chunks = feed.chunk('前置きの文。\n\n' + code + '\n\n後の文。', 'ja')
        self.assertIn(code, chunks)
        self.assertEqual(feed.chunk_header(chunks.index(code), chunks, 'ja')[:22],
                         '--- CHUNK 2/3 [code] (')

    def test_table_and_list_are_not_merged_with_prose(self):
        draft = ('説明の文。\n\n## 比較\n\n| 案 | 費用 |\n| --- | --- |\n| A | 1 |\n\n'
                 '続きの文。\n\n- 一つめ\n- 二つめ\n  続き')
        chunks = feed.chunk(draft, 'ja')
        self.assertEqual(chunks, ['説明の文。', '## 比較\n\n| 案 | 費用 |\n| --- | --- |\n| A | 1 |',
                                  '続きの文。', '- 一つめ\n- 二つめ\n  続き'])
        self.assertEqual([language.kind(c) for c in chunks], ['prose', 'table', 'prose', 'list'])

    def test_opening_sentences_continue_after_a_list(self):
        chunks = feed.chunk('# 題名\n\n- 要点\n- 要点\n\n一文目。二文目。三文目。四文目。', 'ja')
        self.assertEqual(chunks, ['# 題名\n\n- 要点\n- 要点', '一文目。', '二文目。', '三文目。', '四文目。'])

    def test_unclosed_fence_does_not_swallow_the_rest(self):
        self.assertEqual(language.blocks('```\ncode\n\n後の段落。'), ['```\ncode', '後の段落。'])

    def test_overlong_row_is_cut_under_limit(self):
        chunks = feed.chunk('| ' + 'あ' * 2000 + ' |', 'ja')
        self.assertLessEqual(max(map(len, chunks)), 700)
        self.assertEqual(''.join(chunks).replace(' ', ''), '|' + 'あ' * 2000 + '|')

    def test_long_list_is_cut_at_lines(self):
        draft = '\n'.join(f'- 項目{i}の説明です。' + 'あ' * 40 for i in range(40))
        chunks = feed.chunk(draft, 'ja')
        self.assertGreater(len(chunks), 1)
        self.assertLessEqual(max(map(len, chunks)), 700)
        self.assertTrue(all(c.startswith('- ') for c in chunks))

    def test_english_list_is_not_merged_with_prose(self):
        chunks = feed.chunk('Short intro.\n\n## Steps\n\n- one\n- two\n\nShort outro.')
        self.assertEqual(chunks, ['Short intro.', '## Steps\n\n- one\n- two', 'Short outro.'])
        self.assertIn('[list]', feed.chunk_header(1, chunks))

    def test_language_persists_in_both_feed_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draft = root / 'draft.md'
            draft.write_text('文です。' * 500)
            subprocess.run([sys.executable, str(SCRIPTS / 'feed.py'), 'start', str(draft),
                            '--session', str(root / 'session'), '--lang', 'ja'],
                           check=True, capture_output=True)
            state = json.loads((root / 'session/state.json').read_text())
            self.assertEqual(state['language'], 'ja')
            server = feed.Feed(draft, root / 'served', ['mind-tail'], {}, 0, 'ja')
            reader = next(iter(server.readers.values()))
            self.assertIn('characters total', server.start(reader)['briefing'])
            server.next(reader, '主体と作業の関係が分かった。')
            self.assertEqual(reader['cursor'], 1)
            server.flush()
            state = json.loads((root / 'served/mind-tail/state.json').read_text())
            self.assertEqual(state['language'], 'ja')


if __name__ == '__main__':
    unittest.main()
