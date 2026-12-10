"""Начальная подборка рецептов для камер Fujifilm с сенсорами X-Trans IV и X-Trans V."""

from models import Recipe


def get_default_recipes() -> list[Recipe]:
    """Возвращает стартовый набор рецептов Fujifilm X-Trans IV / V."""
    return [
        Recipe(
            name="Kodachrome 64",
            film_simulation="Classic Chrome",
            sensor="X-Trans IV / V",
            dynamic_range="DR200",
            grain_effect="Weak / Small",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Off",
            white_balance="Daylight",
            wb_kelvin="",
            wb_shift_red=2,
            wb_shift_blue=-5,
            highlights=0.0,
            shadows=0.5,
            color=2,
            sharpness=1,
            noise_reduction=-4,
            clarity=3,
            iso="Auto (до 6400)",
            exposure_compensation="0 — +2/3",
            author="Fuji X Weekly",
            notes=(
                "Универсальный дневной рецепт с тёплыми оттенками и глубоким контрастом, "
                "вдохновлённый классической слайд-плёнкой Kodachrome 64.\n\n"
                "Рекомендации по применению:\n"
                "• Лучше всего раскрывается при ярком дневном солнце и в золотой час.\n"
                "• Для ускорения серийной съёмки Clarity можно поставить на 0.\n"
                "• Отлично подходит для уличной фотографии, архитектуры и путешествий."
            ),
        ),
        Recipe(
            name="Reggie's Portra",
            film_simulation="Classic Chrome",
            sensor="X-Trans IV / V",
            dynamic_range="DR400",
            grain_effect="Weak / Small",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Weak",
            white_balance="Auto",
            wb_kelvin="",
            wb_shift_red=2,
            wb_shift_blue=-4,
            highlights=-1.0,
            shadows=-1.0,
            color=2,
            sharpness=-2,
            noise_reduction=-4,
            clarity=0,
            iso="Auto (до 6400)",
            exposure_compensation="+1/3 — +2/3",
            author="Reggie Ballesteros",
            notes=(
                "Мягкий универсальный рецепт с естественными телесными оттенками и "
                "широким динамическим диапазоном в стиле Kodak Portra 400.\n\n"
                "Рекомендации по применению:\n"
                "• Подходит для портретов, повседневной съёмки и переменчивой погоды.\n"
                "• Благодаря Auto WB + тёплому сдвигу даёт стабильный цвет в помещении и на улице.\n"
                "• При съёмке против света не бойтесь чуть переэкспонировать (+1/3..+2/3)."
            ),
        ),
        Recipe(
            name="Pacific Blues",
            film_simulation="Classic Neg.",
            sensor="X-Trans IV / V",
            dynamic_range="DR400",
            grain_effect="Strong / Small",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Strong",
            white_balance="Shade",
            wb_kelvin="",
            wb_shift_red=2,
            wb_shift_blue=-4,
            highlights=-2.0,
            shadows=-1.0,
            color=4,
            sharpness=0,
            noise_reduction=-4,
            clarity=-2,
            iso="Auto (до 6400)",
            exposure_compensation="+1/3 — +1",
            author="Fuji X Weekly",
            notes=(
                "Насыщенный прибрежный рецепт с акцентом на глубокие синие и тёплые золотистые тона.\n\n"
                "Рекомендации по применению:\n"
                "• Идеален для моря, пляжа, неба с облаками и яркого полуденного солнца.\n"
                "• Color Chrome FX Blue на Strong красиво углубляет синеву неба и воды.\n"
                "• В пасмурную погоду может давать избыточно тёплый оттенок из-за Shade ББ."
            ),
        ),
        Recipe(
            name="Superia X-TRA 400",
            film_simulation="Classic Neg.",
            sensor="X-Trans IV / V",
            dynamic_range="DR400",
            grain_effect="Strong / Small",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Strong",
            white_balance="Daylight",
            wb_kelvin="",
            wb_shift_red=-2,
            wb_shift_blue=-4,
            highlights=-1.0,
            shadows=0.5,
            color=2,
            sharpness=-1,
            noise_reduction=-4,
            clarity=-2,
            iso="Auto (до 6400)",
            exposure_compensation="+1/3 — +2/3",
            author="Fuji X Weekly",
            notes=(
                "Характерная зелёно-пурпурная палитра потребительской плёнки Fujifilm Superia 400.\n\n"
                "Рекомендации по применению:\n"
                "• Хорошо работает в городской среде, с неоном в сумерках и листвой днём.\n"
                "• Смягчённая резкость и отрицательная чёткость дают приятный плёночный объём.\n"
                "• Для X-Trans IV и V даёт практически идентичный рисунок."
            ),
        ),
        Recipe(
            name="Nostalgic American",
            film_simulation="Nostalgic Neg.",
            sensor="X-Trans V",
            dynamic_range="DR400",
            grain_effect="Weak / Small",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Weak",
            white_balance="Auto",
            wb_kelvin="",
            wb_shift_red=3,
            wb_shift_blue=-3,
            highlights=-1.5,
            shadows=-0.5,
            color=1,
            sharpness=0,
            noise_reduction=-4,
            clarity=0,
            iso="Auto (до 6400)",
            exposure_compensation="+1/3 — +2/3",
            author="X Receipt Base",
            notes=(
                "Тёплый янтарный рецепт на базе Nostalgic Neg. для камер с сенсором X-Trans V.\n\n"
                "Рекомендации по применению:\n"
                "• Великолепен в закатном свете, интерьерах и при съёмке винтажных деталей.\n"
                "• Мягкие света сохраняют детали на ярком небе и светлых фасадах.\n"
                "• Отлично передаёт рыжие, охристые и жёлтые оттенки."
            ),
        ),
        Recipe(
            name="REALA ACE Everyday",
            film_simulation="REALA ACE",
            sensor="X-Trans V",
            dynamic_range="DR200",
            grain_effect="Weak / Small",
            color_chrome_effect="Weak",
            color_chrome_fx_blue="Weak",
            white_balance="Auto (White Priority)",
            wb_kelvin="",
            wb_shift_red=1,
            wb_shift_blue=-2,
            highlights=-1.0,
            shadows=0.5,
            color=1,
            sharpness=0,
            noise_reduction=-4,
            clarity=0,
            iso="Auto (до 6400)",
            exposure_compensation="0 — +1/3",
            author="X Receipt Base",
            notes=(
                "Сбалансированный повседневный рецепт на основе симуляции REALA ACE (X-Trans V).\n\n"
                "Рекомендации по применению:\n"
                "• Нейтральный, но выразительный цвет с аккуратным контрастом.\n"
                "• Подходит как базовый профиль «на каждый день» для семьи, поездок и репортажа.\n"
                "• White Priority сохраняет чистые белые оттенки при смешанном освещении."
            ),
        ),
        Recipe(
            name="CineStill 800T",
            film_simulation="Eterna / Cinema",
            sensor="X-Trans IV / V",
            dynamic_range="DR400",
            grain_effect="Weak / Large",
            color_chrome_effect="Strong",
            color_chrome_fx_blue="Weak",
            white_balance="Incandescent",
            wb_kelvin="",
            wb_shift_red=-2,
            wb_shift_blue=-3,
            highlights=0.0,
            shadows=1.0,
            color=2,
            sharpness=-1,
            noise_reduction=-4,
            clarity=-3,
            iso="Auto (до 12800)",
            exposure_compensation="-1/3 — +1/3",
            author="Fuji X Weekly",
            notes=(
                "Ночной кинорецепт с холодными тенями и мягким свечением источников света.\n\n"
                "Рекомендации по применению:\n"
                "• Создан для вечернего и ночного города, неона, витрин и уличных фонарей.\n"
                "• При использовании светофильтра Black Pro-Mist 1/4 или 1/8 эффект максимально близок к плёнке.\n"
                "• При дневной съёмке даёт выраженный холодный сине-зелёный оттенок."
            ),
        ),
        Recipe(
            name="Tri-X 400",
            film_simulation="Acros + R",
            sensor="X-Trans IV / V",
            dynamic_range="DR200",
            grain_effect="Strong / Large",
            color_chrome_effect="Off",
            color_chrome_fx_blue="Off",
            white_balance="Daylight",
            wb_kelvin="",
            wb_shift_red=0,
            wb_shift_blue=0,
            highlights=1.0,
            shadows=2.0,
            color=0,
            sharpness=1,
            noise_reduction=-4,
            clarity=2,
            iso="Auto (до 12800)",
            exposure_compensation="0 — +2/3",
            author="Fuji X Weekly",
            notes=(
                "Классический контрастный чёрно-белый рецепт с выразительным зерном в духе Kodak Tri-X 400.\n\n"
                "Рекомендации по применению:\n"
                "• Красный фильтр (+R) затемняет голубое небо и выделяет светлые облака и архитектуру.\n"
                "• Для более мягкой кожи в портретах переключите симуляцию на Acros + Ye или обычный Acros.\n"
                "• Отлично смотрится на высоком ISO в сумерках и в стрит-фотографии."
            ),
        ),
        Recipe(
            name="Ilford HP5 Plus 400",
            film_simulation="Acros",
            sensor="X-Trans IV / V",
            dynamic_range="DR200",
            grain_effect="Strong / Small",
            color_chrome_effect="Off",
            color_chrome_fx_blue="Off",
            white_balance="Auto",
            wb_kelvin="",
            wb_shift_red=0,
            wb_shift_blue=0,
            highlights=-1.0,
            shadows=1.0,
            color=0,
            sharpness=-1,
            noise_reduction=-4,
            clarity=0,
            iso="Auto (до 12800)",
            exposure_compensation="0 — +1/3",
            author="Fuji X Weekly",
            notes=(
                "Мягкий пластичный монохром с хорошей проработкой полутонов и глубокими тенями.\n\n"
                "Рекомендации по применению:\n"
                "• Универсальный ч/б выбор для документальной съёмки, портретов и пасмурных дней.\n"
                "• Отрицательные света удерживают детали на светлых участках без жёстких пересветов."
            ),
        ),
        Recipe(
            name="Astia Summer Soft",
            film_simulation="Astia / Soft",
            sensor="X-Trans IV / V",
            dynamic_range="DR200",
            grain_effect="Weak / Small",
            color_chrome_effect="Weak",
            color_chrome_fx_blue="Off",
            white_balance="Daylight",
            wb_kelvin="",
            wb_shift_red=3,
            wb_shift_blue=-3,
            highlights=-1.5,
            shadows=-0.5,
            color=1,
            sharpness=-1,
            noise_reduction=-4,
            clarity=-1,
            iso="Auto (до 3200)",
            exposure_compensation="+1/3 — +2/3",
            author="X Receipt Base",
            notes=(
                "Нежный летний рецепт с деликатной передачей кожи и пастельными светлыми тонами.\n\n"
                "Рекомендации по применению:\n"
                "• Отлично подходит для портретов на открытом воздухе, цветов и семейных прогулок.\n"
                "• Хорошо работает в контровом свете на закате."
            ),
        ),
        Recipe(
            name="Provia 100F Slide",
            film_simulation="Provia / Standard",
            sensor="X-Trans IV / V",
            dynamic_range="DR200",
            grain_effect="Weak / Small",
            color_chrome_effect="Weak",
            color_chrome_fx_blue="Weak",
            white_balance="Daylight",
            wb_kelvin="",
            wb_shift_red=1,
            wb_shift_blue=-2,
            highlights=-0.5,
            shadows=0.5,
            color=2,
            sharpness=1,
            noise_reduction=-4,
            clarity=1,
            iso="Auto (до 3200)",
            exposure_compensation="0",
            author="X Receipt Base",
            notes=(
                "Чистая и точная цветопередача с лёгким плёночным оттенком по мотивам Fujichrome Provia 100F.\n\n"
                "Рекомендации по применению:\n"
                "• Прекрасно передаёт природные ландшафты, зелень и синее небо без перенасыщения.\n"
                "• Подходит для ситуаций, когда нужна достоверная передача цветов."
            ),
        ),
    ]
