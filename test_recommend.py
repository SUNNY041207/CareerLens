import unittest
from types import SimpleNamespace
from test_context import api
import matching


class RetrievalTests(unittest.TestCase):
    def run_case(self, resume, **filters):
        p = dict(city='', target='', kind='', resume=resume)
        return matching.recommend(api.rows, SimpleNamespace(**{**p, **filters}))

    def test_without_dictionary_skills(self):
        r = self.run_case('曾在医院病房协助护士完成日常护理，负责患者生命体征监测和静脉输液。')
        self.assertFalse(r['skills'])
        self.assertEqual(r['candidates'], 300)
        self.assertIn('护士', r['items'][0]['title'])
        self.assertNotIn('内容安全审核员', r['items'][0]['title'])

    def test_weak_skill_preserves_filter(self):
        r = self.run_case('使用 Excel 整理合同审查记录，协助法务部门参与诉讼', target='法务', city='上海')
        self.assertTrue(r['items'])
        for j in r['items']:
            self.assertIn('法务', j['title'])
            self.assertIn('上海', j['cities'])

    def test_empty_and_unrelated(self):
        for text in ('......', 'xzyqwvzzz'):
            self.assertFalse(self.run_case(text)['items'])
        self.assertFalse(self.run_case('熟悉 Java 和 MySQL', city='不存在的城市')['items'])
