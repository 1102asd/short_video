from __future__ import annotations

from app.adapters.base import StoryDraft, StoryRequest, StorySceneDraft


class MockTextModel:
    """Offline story generator with stable pacing and visual continuity."""

    def generate_story(self, request: StoryRequest) -> StoryDraft:
        emphasis = request.premise.rstrip("。！？ ")
        scene_count = 8 if request.target_duration <= 120 else 10
        duration = request.target_duration / scene_count

        character_bible = (
            "统一人物：一位二十岁左右的讲述者，深色粗布外衣，随身带着一盏旧铜灯；"
            "同一张清瘦面孔，不换服装。关键配角保持同一轮廓与配色。"
        )
        style_prompt = (
            f"{request.genre}故事插画，{request.tone}，电影感竖构图，"
            "低饱和暖灰与墨蓝，柔和体积光，细腻颗粒，画面中不出现文字。"
        )
        beats = [
            (
                f"故事要从一句话说起：{emphasis}。",
                "暴雨将至的山路远景，主角提着旧铜灯从雾里出现",
            ),
            (
                "天刚擦黑，主角沿着旧路往前。风从石缝里穿过，像有人在低声念一个名字。",
                "湿滑山路与石阶，主角背影，铜灯是唯一暖色光源",
            ),
            (
                "村口的老人拦住他，说那盏灯不能借。主角却听见屋里传来熟悉的咳嗽声。",
                "村口木门前，老人伸手阻拦，主角侧脸被灯光切开",
            ),
            (
                "门后没有人，只有一张被雨水泡皱的旧照片。照片上的脸，正慢慢变成主角自己。",
                "昏暗屋内桌面特写，旧照片、雨滴和铜灯倒影",
            ),
            (
                "他吹灭灯，黑暗里却亮起无数盏灯。每一盏灯后面，都站着一个忘记归路的人。",
                "黑暗空间里成排漂浮的小灯，远处隐约的人影",
            ),
            (
                "山神终于开口：借来的不是光，而是一段记忆。主角必须决定，把谁从心里交出去。",
                "巨大山神剪影与渺小主角对峙，冷蓝雾气，中央一点暖光",
            ),
            (
                "他选择留下自己的名字。天亮时，村里没人再记得他，只有那盏灯还在等他回家。",
                "清晨石阶上孤零零的铜灯，远山褪去雨雾",
            ),
            (
                "后来每逢暴雨夜，山路上都会亮起一盏灯。它照不亮答案，只提醒赶路的人："
                "有些故事，必须有人记得。",
                "雨夜山路尽头的一盏灯，极远景，留出标题安全区",
            ),
        ]

        if scene_count == 10:
            beats.insert(4, ("他想起小时候，祖母也曾这样提灯走过同一条路。", "记忆中的雨巷，小主角牵着祖母的手"))
            beats.insert(8, ("铜灯里没有火，只有一枚写着生辰的薄木片。", "铜灯内部特写，薄木片上的刻痕"))

        scenes = [
            StorySceneDraft(
                narration=narration,
                image_prompt=(
                    f"{style_prompt}；{character_bible}；镜头 {index}：{visual}"
                ),
                duration=round(duration, 2),
                transition="push" if index % 2 else "fade",
            )
            for index, (narration, visual) in enumerate(beats[:scene_count], start=1)
        ]

        return StoryDraft(
            summary=f"{request.genre}故事《{request.title}》：{request.premise}",
            character_bible=character_bible,
            style_prompt=style_prompt,
            scenes=scenes,
        )
