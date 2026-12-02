"""
This file compiles the code in Web Browser Engineering,
up to and including Chapter 2 (Drawing to the Screen),
without exercises.
"""

import tkinter
import tkinter.font
from chap1 import URL
from parser import Text, Element, HTMLParser
from tkinter import BOTH
from layout import DocumentLayout, HSTEP, VSTEP, paint_tree
from css_parser import CSSParser, style
import os

SCROLL_STEP = 100

CSS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser.css")
with open(CSS_PATH) as f:
    DEFAULT_STYLE_SHEET = CSSParser(f.read()).parse()
# Trackpad deltas are already in pixels, so this is just a speed multiplier.
TOUCHPAD_SPEED = 3


class Browser:
    def __init__(self):
        self.window = tkinter.Tk()
        self.WIDTH = 800 
        self.HEIGHT = 600
        self.current_part_height = self.HEIGHT
        self.canvas = tkinter.Canvas(
            self.window,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg="white",
        )
        self.canvas.pack(fill="both",expand=True)
        

        self.scroll = self.HEIGHT
        self.text = ""
        self.display_list = []
        self.document_height = 0
        self.window.bind("<Down>", self.scrolldown)
        self.window.bind("<Up>", self.scrollup)
        self.window.bind_all("<MouseWheel>", self.mouse_wheel_scroll)
        self.window.bind_all("<TouchpadScroll>", self.touchpad_scroll)
        self.window.bind("<Configure>", self.resize)

    def load(self, url):
        body = url.request()
        self.nodes = HTMLParser(body).parse()
        rules = DEFAULT_STYLE_SHEET.copy()
        style(self.nodes, rules)
        self.document = DocumentLayout(self.nodes)
        self.document.layout(self.WIDTH)
        self.display_list = []
        paint_tree(self.document, self.display_list)
        self.document_height = self.document.height
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        if self.document_height >= self.HEIGHT:
            scrollbar_y = (self.scroll / self.document_height) * self.HEIGHT
            scrollbar_y = max(20,scrollbar_y)
               
            self.canvas.create_rectangle(
                self.WIDTH - 10, scrollbar_y-20,      # Top-left corner
                self.WIDTH , scrollbar_y,    # Bottom-right corner
                fill="lightblue",
                outline="black",
                width=3
            )


        for cmd in self.display_list:
            if cmd.top > self.scroll + self.HEIGHT: continue
            if cmd.bottom < self.scroll: continue
            cmd.execute(self.scroll, self.canvas)

    def scrolldown(self, e):  
        max_y = max(self.document.height + 2*VSTEP - HEIGHT, 0)
        self.scroll = min(self.scroll + SCROLL_STEP, max_y)
        self.draw() 

    def scrollup(self, e):
        self.scroll -= SCROLL_STEP
        if self.scroll < 0:
            self.scroll =0
        self.draw()    

    def mouse_wheel_scroll(self, e):
        self.scroll+= SCROLL_STEP
        self.draw()
        print(e, flush=True)

    def touchpad_scroll(self, e):
        # e.delta packs both axes: dx in the high 16 bits, dy sign-extended in
        # the low 16 bits. A downward scroll therefore arrives as a large
        # positive number, so the raw value can't be compared against zero.
        _dx, dy = self.window.tk.call("tk::PreciseScrollDeltas", e.delta)
        if dy == 0:
            return
        self.scroll -= dy * TOUCHPAD_SPEED
        if self.scroll < 0:
            self.scroll = 0
        elif self.scroll > self.document_height:
             max_y = max(self.document.height + 2*VSTEP - self.HEIGHT, 0)
             self.scroll = min(self.scroll + SCROLL_STEP, max_y)

        self.draw()

    def resize(self,e):
        self.HEIGHT = e.height 
        self.WIDTH = e.width
        self.document = None
        self.document = DocumentLayout(self.nodes)
        self.document.layout(self.WIDTH)
        self.display_list = []
        paint_tree(self.document, self.display_list)
        self.document_height = self.document.height
        self.draw()




if __name__ == "__main__":
    import sys

    Browser().load(URL(sys.argv[1] if len(sys.argv) > 1 else "about:blank"))
    tkinter.mainloop()
