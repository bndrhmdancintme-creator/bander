from manim import *
class T(Scene):
    def construct(self):
        t = Text("حكمة اليوم", font="Tajawal", weight=HEAVY, font_size=96)
        self.play(Write(t), run_time=1)
