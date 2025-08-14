import unittest
from unittest.mock import patch
import datetime
from genoutfit_api.utilities.nine_star import NineStarAnalyzer

# filepath: /home/allen/workspaces/genoutfit/genoutfit_api/tests/utilities/test_nine_star.py

class TestNineStarAnalyzer(unittest.TestCase):

    def setUp(self):
        self.analyzer = NineStarAnalyzer()

    def test_calculate_ming_gua_number(self):
        self.assertEqual(self.analyzer._calculate_ming_gua_number(1990, "男"), 4)
        self.assertEqual(self.analyzer._calculate_ming_gua_number(1990, "女"), 7)
        self.assertEqual(self.analyzer._calculate_ming_gua_number(2023, "男"), 9)
        self.assertEqual(self.analyzer._calculate_ming_gua_number(2023, "女"), 9)

        with self.assertRaises(ValueError):
            self.analyzer._calculate_ming_gua_number(1800, "男")
        with self.assertRaises(ValueError):
            self.analyzer._calculate_ming_gua_number(2200, "女")
        with self.assertRaises(ValueError):
            self.analyzer._calculate_ming_gua_number(1990, "錯誤性別")

    def test_get_basic_nine_star_info(self):
        info = self.analyzer.get_basic_nine_star_info(1990, "男")
        self.assertEqual(info["計算數字"], 4)
        self.assertEqual(info["命卦"], "巽")
        self.assertEqual(info["五行"], "木")
        self.assertEqual(info["本命九星"], "四綠木星")
        self.assertEqual(info["本命九星顏色"], "綠")

        info = self.analyzer.get_basic_nine_star_info(1985, "女")
        self.assertEqual(info["計算數字"], 5)
        self.assertEqual(info["命卦"], "艮")
        self.assertEqual(info["五行"], "土")
        self.assertEqual(info["本命九星"], "五黃土星")
        self.assertEqual(info["本命九星顏色"], "黃")
    
    def test_get_ganzhi_info(self):
        date = datetime.date(2024, 2, 4)
        ganzhi_name, ganzhi_index, zhi_index = self.analyzer._get_ganzhi_info(date)
        self.assertEqual(ganzhi_name, "甲辰寅")
        self.assertEqual(ganzhi_index, 2)
        self.assertEqual(zhi_index, 2)

        date = datetime.date(2024, 2, 5)
        ganzhi_name, ganzhi_index, zhi_index = self.analyzer._get_ganzhi_info(date)
        self.assertEqual(ganzhi_name, "乙巳卯")
        self.assertEqual(ganzhi_index, 3)
        self.assertEqual(zhi_index, 3)

    def test_calculate_daily_star_number(self):
        # Test date within 冬至後到夏至前 (2024-03-15)
        date1 = datetime.date(2024, 3, 15)
        star_num1 = self.analyzer._calculate_daily_star_number(date1)
        self.assertEqual(star_num1, 6)

        # Test date within 夏至後到冬至前 (2024-07-15)
        date2 = datetime.date(2024, 7, 15)
        star_num2 = self.analyzer._calculate_daily_star_number(date2)
        self.assertEqual(star_num2, 4)

    def test_get_daily_flying_star(self):
        # Test date (2024-03-15)
        date = datetime.date(2024, 3, 15)
        flying_star_info = self.analyzer.get_daily_flying_star(date)
        self.assertEqual(flying_star_info["入中宮飛星數字"], 6)
        self.assertEqual(flying_star_info["入中宮飛星"], "六白金星")
        self.assertEqual(flying_star_info["五行"], "金")
        self.assertEqual(flying_star_info["推薦顏色"], "白")

    def test_recommend_color(self):
        # 流日飛星五行生本命五行
        result1 = self.analyzer.recommend_color("木", "綠", "水", "白")
        self.assertEqual(result1["推薦顏色"], "白")

        # 本命五行生流日飛星五行
        result2 = self.analyzer.recommend_color("木", "綠", "火", "赤")
        self.assertEqual(result2["推薦顏色"], "綠")

        # 流日飛星五行剋本命五行，且能找到相生顏色
        result3 = self.analyzer.recommend_color("木", "綠", "金", "白")
        self.assertEqual(result3["推薦顏色"], "白")

        # 流日飛星五行剋本命五行，但找不到相生顏色，回傳本命顏色
        result4 = self.analyzer.recommend_color("水", "白", "土", "黃")
        self.assertEqual(result4["推薦顏色"], "金")

        # 其他情況，推薦本命九星顏色
        result5 = self.analyzer.recommend_color("木", "綠", "木", "碧")
        self.assertEqual(result5["推薦顏色"], "綠")

    @patch('genoutfit_api.utilities.nine_star.datetime.date')
    def test_calculate_daily_star_number_edge_cases(self, mock_date):
        # Test around winter solstice
        mock_date.today.return_value = datetime.date(2024, 12, 20)
        mock_date.side_effect = lambda year, month, day: datetime.date(year, month, day)
        star_num = self.analyzer._calculate_daily_star_number(datetime.date(2024, 12, 20))
        self.assertIsInstance(star_num, int)

        # Test around summer solstice
        mock_date.today.return_value = datetime.date(2024, 6, 20)
        star_num = self.analyzer._calculate_daily_star_number(datetime.date(2024, 6, 20))
        self.assertIsInstance(star_num, int)

    def test_recommend_color_no_match_sheng_color(self):
        # Mock _nine_star_map to not find a 生 color
        analyzer = NineStarAnalyzer()
        analyzer._nine_star_map = {
            1: {"命卦": "坎", "五行": "水", "本命九星": "一白水星", "本命九星顏色": "白"},
            2: {"命卦": "坤", "五行": "土", "本命九星": "二黑土星", "本命九星顏色": "黑"},
            3: {"命卦": "震", "五行": "木", "本命九星": "三碧木星", "本命九星顏色": "碧"},
        }
        result = analyzer.recommend_color("金", "白", "火", "赤")
        self.assertEqual(result["推薦顏色"], "白")

    def test_get_basic_nine_star_info_gender_edge_case(self):
        # Test gender edge case for number 5
        info_male = self.analyzer.get_basic_nine_star_info(1985, "男")
        self.assertEqual(info_male["命卦"], "坤")

        info_female = self.analyzer.get_basic_nine_star_info(1985, "女")
        self.assertEqual(info_female["命卦"], "艮")

    def test_ganzhi_edge_cases(self):
        # Test REF_DATE
        date = datetime.date(2024, 2, 4)
        ganzhi_name, ganzhi_index, zhi_index = self.analyzer._get_ganzhi_info(date)
        self.assertEqual(ganzhi_name, "甲辰寅")
        self.assertEqual(ganzhi_index, 2)
        self.assertEqual(zhi_index, 2)

        # Test a year later
        date = datetime.date(2025, 2, 4)
        ganzhi_name, ganzhi_index, zhi_index = self.analyzer._get_ganzhi_info(date)
        self.assertEqual(ganzhi_index, 367 % 60 + 2)
        
    def test_recommend_color_same_wuxing(self):
        # Test same wuxing for ming and day
        result = self.analyzer.recommend_color("水", "白", "水", "黑")
        self.assertEqual(result["推薦顏色"], "白")

    def test_nine_star_map_coverage(self):
        # Test all numbers in nine_star_map
        for i in range(1, 10):
            info = self.analyzer._nine_star_map.get(i)
            self.assertIsNotNone(info)
            self.assertIn("命卦", info)
            self.assertIn("五行", info)
            self.assertIn("本命九星", info)
            self.assertIn("本命九星顏色", info)

if __name__ == '__main__':
    unittest.main()