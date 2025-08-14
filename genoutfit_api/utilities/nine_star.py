# -*- coding: utf-8 -*-
import os
import json
import configparser
import datetime
from typing import Dict, Any
from .logger_config import logger
class NineStarAnalyzer:
    """
    一個整合了本命、流日飛星的高級紫白九星分析器。

    這個類別負責：
    1. 根據使用者的出生資料，計算其本命九星及推薦的顏色。
    2. 以當前系統日期為基準，計算流日入中宮的飛星及推薦的顏色。
    3. 綜合本命、流日給予推薦當日適配的顏色。

    """

    def __init__(self):
        """初始化分析器。"""
        self._nine_star_map = {
            1: {"命卦": "坎", "五行": "水", "本命九星": "一白水星", "本命九星顏色": "白"},
            2: {"命卦": "坤", "五行": "土", "本命九星": "二黑土星", "本命九星顏色": "黑"},
            3: {"命卦": "震", "五行": "木", "本命九星": "三碧木星", "本命九星顏色": "碧"},
            4: {"命卦": "巽", "五行": "木", "本命九星": "四綠木星", "本命九星顏色": "綠"},
            5: {"命卦": "男：坤 / 女：艮", "五行": "土", "本命九星": "五黃土星", "本命九星顏色": "黃"},
            6: {"命卦": "乾", "五行": "金", "本命九星": "六白金星", "本命九星顏色": "白"},
            7: {"命卦": "兌", "五行": "金", "本命九星": "七赤金星", "本命九星顏色": "赤"},
            8: {"命卦": "艮", "五行": "土", "本命九星": "八白土星", "本命九星顏色": "白"},
            9: {"命卦": "離", "五行": "火", "本命九星": "九紫火星", "本命九星顏色": "紫"},
        }
        self.GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
        self.ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
        # 干支參考點: 2024-02-04 是 甲辰年 的 丙寅日 (干支序數 2)
        self.REF_DATE = datetime.date(2024, 2, 4)
        self.REF_GANZHI_DAY_INDEX = 2  # 丙寅日

        # 五行相生、相剋對照表
        self.wuxing_sheng = {
            "水": "木", "木": "火", "火": "土", "土": "金", "金": "水"
        }
        self.wuxing_ke = {
            "水": "火", "火": "金", "金": "木", "木": "土", "土": "水"
        }

    def _calculate_ming_gua_number(self, birth_year: int, gender: str) -> int:
        """根據西元出生年和性別計算命卦數字。"""
        if not (1900 <= birth_year <= 2100):
            raise ValueError("出生年份必須介於 1900 年和 2100 年之間。")
        if gender not in ["男", "女"]:
            raise ValueError("性別必須是 '男' 或 '女'。")

        year_last_two_digits = birth_year % 100
        if birth_year < 2000:
            remainder = (100 - year_last_two_digits) % 9 if gender == "男" else (year_last_two_digits - 4) % 9
        else:
            remainder = (99 - year_last_two_digits) % 9 if gender == "男" else (year_last_two_digits + 6) % 9
        return 9 if remainder == 0 else remainder

    def get_basic_nine_star_info(self, birth_year: int, gender: str) -> Dict[str, Any]:
        """獲取基礎的九星資料。"""
        ming_gua_number = self._calculate_ming_gua_number(birth_year, gender)
        basic_info = self._nine_star_map.get(ming_gua_number, {}).copy()
        
        specific_ming_gua = basic_info.get("命卦", "")
        if ming_gua_number == 5:
            specific_ming_gua = "坤" if gender == "男" else "艮"
        basic_info["命卦"] = specific_ming_gua
        
        return {"計算數字": ming_gua_number, **basic_info}

    def _get_ganzhi_info(self, current_date: datetime.date):
        """計算給定日期的干支名稱、干支序數(0-59)和地支序數(0-11)。"""
        delta_days = (current_date - self.REF_DATE).days
        ganzhi_index = (self.REF_GANZHI_DAY_INDEX + delta_days) % 60
        gan_index = ganzhi_index % 10
        zhi_index = ganzhi_index % 12
        ganzhi_name = self.GAN[gan_index] + self.ZHI[zhi_index]
        return ganzhi_name, ganzhi_index, zhi_index

    def _calculate_daily_star_number(self, current_date: datetime.date) -> int:
        """計算當日的入中宮飛星數字 (日飛星)。"""
        year = current_date.year
        # 近似節氣日期
        summer_solstice = datetime.date(year, 6, 21)
        winter_solstice_prev = datetime.date(year - 1, 12, 21)

        _, ganzhi_index, _ = self._get_ganzhi_info(current_date)
        
        # 日紫白根據節氣順逆行
        # 冬至後到夏至前用上元，順行遞減
        if winter_solstice_prev < current_date < summer_solstice:
            # 上元甲子一白起
            start_star = 1
            star_num = (start_star - (ganzhi_index % 60)) % 9
        # 夏至後到冬至前用下元，逆行遞增
        else:
            # 下元甲子七赤起 (也有用四綠的說法，此處採七赤)
            start_star = 7
            star_num = (start_star + (ganzhi_index % 60)) % 9

        return 9 if star_num == 0 else star_num
        
    def get_daily_flying_star(self, current_date: datetime.date) -> Dict[str, Any]:
        """計算指定日期的流日飛星盤。"""
        center_star_num = self._calculate_daily_star_number(current_date)
        star_info = self._nine_star_map.get(center_star_num, {}).copy()
        return {
            "入中宮飛星數字": center_star_num,
            "入中宮飛星": star_info.get("本命九星"),
            "五行": star_info.get("五行"),
            "推薦顏色": star_info.get("本命九星顏色")
        }

    def recommend_color(self, ming_wuxing: str, ming_color: str, day_wuxing: str, day_color: str) -> Dict[str, str]:
        # 流日飛星五行生本命五行 → 推薦流日飛星顏色
        if self.wuxing_sheng.get(day_wuxing) == ming_wuxing:
            return {"推薦顏色": day_color, "說明": f"流日飛星五行({day_wuxing})生本命五行({ming_wuxing})，推薦流日飛星顏色增益。"}
        # 本命五行生流日飛星五行 → 推薦本命九星顏色
        if self.wuxing_sheng.get(ming_wuxing) == day_wuxing:
            return {"推薦顏色": ming_color, "說明": f"本命五行({ming_wuxing})生流日飛星五行({day_wuxing})，推薦本命九星顏色助人。"}
        # 流日飛星五行剋本命五行 → 建議避開流日飛星顏色，並採用能生本命五行之九星顏色
        if self.wuxing_ke.get(day_wuxing) == ming_wuxing:
            # 找出能生本命五行的五行
            sheng_wuxing = None
            for k, v in self.wuxing_sheng.items():
                if v == ming_wuxing:
                    sheng_wuxing = k
                    break
            # 找出對應顏色
            sheng_color = None
            for star in self._nine_star_map.values():
                if star.get("五行") == sheng_wuxing:
                    sheng_color = star.get("本命九星顏色")
                    break
            if sheng_color:
                return {
                    "推薦顏色": sheng_color,
                    "說明": f"流日飛星五行({day_wuxing})剋本命五行({ming_wuxing})，建議避開流日飛星顏色，並採用能生本命五行({sheng_wuxing})之九星顏色({sheng_color})增益。"
                }
            else:
                return {
                    "推薦顏色": ming_color,
                    "說明": f"流日飛星五行({day_wuxing})剋本命五行({ming_wuxing})，建議避開流日飛星顏色，預設本命九星顏色。"
                }
        # 其他情況，推薦本命九星顏色
        return {"推薦顏色": ming_color, "說明": "五行無明顯生剋，推薦本命九星顏色。"}

def main():
    print("--- 紫白九星本命與流日推薦顏色查詢工具 ---")
    print(f"---   {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}   ---")

    config = configparser.ConfigParser()
    config_file = 'config.ini'
    if not os.path.exists(config_file):
        print(f"錯誤：找不到設定檔 '{config_file}'")
        print("請建立 config.ini 檔案，並填入您的個人資料，格式如下：")
        print("""
[UserProfile]
BirthYear = 1990
Gender = 女
        """)
        return
    config.read(config_file, encoding='utf-8')
    try:
        birth_year = config.getint('UserProfile', 'BirthYear')
        gender = config.get('UserProfile', 'Gender')
        if gender not in ["男", "女"]:
            raise ValueError("性別必須是 '男' 或 '女'")
    except (configparser.NoSectionError, configparser.NoOptionError, ValueError) as e:
        print(f"錯誤：請在 config.ini 的 [UserProfile] 區段中設定有效的 BirthYear 和 Gender。錯誤訊息: {e}")
        return

    analyzer = NineStarAnalyzer()
    current_date = datetime.date.today()
    basic_info = analyzer.get_basic_nine_star_info(birth_year, gender)
    daily_star = analyzer.get_daily_flying_star(current_date)

    # 推薦當日適配顏色
    ming_wuxing = basic_info.get("五行")
    ming_color = basic_info.get("本命九星顏色")
    day_wuxing = daily_star.get("五行")
    day_color = daily_star.get("推薦顏色")
    color_recommend = analyzer.recommend_color(ming_wuxing, ming_color, day_wuxing, day_color)

    result = {
        "查詢時間": current_date.isoformat(),
        "使用者資料": {"出生年份": birth_year, "性別": gender},
        "本命九星": {
            "星": basic_info.get("本命九星"),
            "五行": ming_wuxing,
            "推薦顏色": ming_color
        },
        "今日入中宮飛星": {
            "星": daily_star.get("入中宮飛星"),
            "五行": day_wuxing,
            "推薦顏色": day_color
        },
        "今日適配增益顏色": color_recommend
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()