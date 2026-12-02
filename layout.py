"""
This file compiles the code in Web Browser Engineering,
up to and including Chapter 5 (Laying out Pages),
without exercises.
"""

import socket
import ssl
import tkinter
import tkinter.font
from parser import Text, Element
HSTEP, VSTEP = 13, 18


FONTS = {}

def get_font(size, weight, style):
    key = (size, weight, style)
    if key not in FONTS:
        font = tkinter.font.Font(size=size, weight=weight,
            slant=style)
        label = tkinter.Label(font=font)
        FONTS[key] = (font, label)
    return FONTS[key][0]


BLOCK_ELEMENTS = [
    "html", "body", "article", "section", "nav", "aside",
    "h1", "h2", "h3", "h4", "h5", "h6", "hgroup", "header",
    "footer", "address", "p", "hr", "pre", "blockquote",
    "ol", "ul", "menu", "li", "dl", "dt", "dd", "figure",
    "figcaption", "main", "div", "table", "form", "fieldset",
    "legend", "details", "summary"
]

def is_block_element(node):
    if not isinstance(node, Element):
        return False
    return node.tag in BLOCK_ELEMENTS


class BlockLayout:
    def __init__(self, node, parent, previous):
        self.node = node if isinstance(node, list) else [node]
        self.parent = parent
        self.previous = previous
        self.children = []
        self.x = None
        self.y = None
        self.width = None
        self.height = None
        self.indent = None
        self.display_list = []

    def layout(self):
        self.x = self.parent.x
        self.width = self.parent.width

        if self.previous:
            self.y = self.previous.y + self.previous.height
        else:
            self.y = self.parent.y

        mode = self.layout_mode()
        toc = isinstance(self.node[0], Element) and self.node[0].tag == "nav" and self.node[0].attributes.get("id") == "toc"
        if mode == "block":
            if toc:
                self.y += VSTEP
            previous = None
            run = []
            skip_next = False
            children = self.node[0].children
            for i, child in enumerate(children):
                if isinstance(child, Element) and child.tag == "head":
                    continue

                if skip_next:
                    skip_next = False
                    continue

                if not is_block_element(child):
                    run.append(child)
                    continue

                if run:
                    next = BlockLayout(run, self, previous)
                    self.children.append(next)
                    previous = next
                    run = []

                if child.tag == "h6" and \
                        i + 1 < len(children) and \
                        isinstance(children[i + 1], Element) and \
                        children[i + 1].tag == "p":
                    next = BlockLayout([child, children[i + 1]], self, previous)
                    self.children.append(next)
                    previous = next
                    skip_next = True
                    continue

                next = BlockLayout(child, self, previous)
                self.children.append(next)
                previous = next

            if run:
                next = BlockLayout(run, self, previous)
                self.children.append(next)
                previous = next
        else:
            self.indent = 0
            self.cursor_x = 0
            self.cursor_y = 0
            self.weight = "normal"
            self.style = "roman"
            self.size = 12

            self.line = []
            if len(self.node) == 1 and isinstance(self.node[0], Element) and self.node[0].tag == "li":
                self.cursor_x += HSTEP * 2
                self.indent = HSTEP *2
            self.recurse(self.node)
            self.flush()

        for child in self.children:
            child.layout()

        if mode == "block":
            self.height = sum([
                child.height for child in self.children])
        else:
            self.height = self.cursor_y

    def layout_mode(self):
        if len(self.node) > 1 or isinstance(self.node[0], Text):
            return "inline"
        node = self.node[0]
        if any(is_block_element(child) for child in node.children):
            return "block"
        elif node.children:
            return "inline"
        else:
            return "block"
    def recurse(self, nodes):
        for node in nodes:
            if isinstance(node, Text):
                for word in node.text.split():
                    self.word(word)
            else:
                self.open_tag(node.tag)
                self.recurse(node.children)
                self.close_tag(node.tag)

    def open_tag(self, tag):
        if tag == "i":
            self.style = "italic"
        elif tag == "b":
            self.weight = "bold"
        elif tag == "small":
            self.size -= 2
        elif tag == "big":
            self.size += 4
        elif tag == "h6":
            self.weight = "bold"
        elif tag == "br":
            self.flush()

    def close_tag(self, tag):
        if tag == "i":
            self.style = "roman"
        elif tag == "b":
            self.weight = "normal"
        elif tag == "small":
            self.size += 2
        elif tag == "big":
            self.size -= 4
        elif tag == "h6":
            self.weight = "normal"
        elif tag == "p":
            self.flush()
            self.cursor_y += VSTEP

    def word(self, word):
        font = get_font(self.size, self.weight, self.style)
        w = font.measure(word)
        if self.cursor_x + w > self.width:
            self.flush()
        self.line.append((self.cursor_x, word, font))
        self.cursor_x += w + font.measure(" ")

    def flush(self):
        if not self.line: return
        metrics = [font.metrics() for x, word, font in self.line]
        max_ascent = max([metric["ascent"] for metric in metrics])
        baseline = self.cursor_y + 1.25 * max_ascent
        for rel_x, word, font in self.line:
            x = self.x + rel_x
            y = self.y + baseline - font.metrics("ascent")
            self.display_list.append((x, y, word, font))
        self.cursor_x = 0 + self.indent
        self.line = []
        max_descent = max([metric["descent"] for metric in metrics])
        self.cursor_y = baseline + 1.25 * max_descent

    def paint(self):
        cmds = []
        node = self.node[0]
        if len(self.node) == 1:
            bgcolor = node.style.get("background-color", "transparent")
            if bgcolor != "transparent":
                x2, y2 = self.x + self.width, self.y + self.height
                rect = DrawRect(self.x, self.y, x2, y2, bgcolor)
                cmds.append(rect)

        if len(self.node) == 1 and isinstance(node, Element) and node.tag == "nav" and \
                node.attributes.get("id") == "toc":
            top = self.y - VSTEP
            cmds.append(DrawRect(
                self.x, top, self.x + self.width, top + VSTEP, "gray"))
            cmds.append(DrawText(
                self.x + HSTEP, top,
                "Table of Contents", get_font(12, "normal", "roman")))

        if len(self.node) == 1 and isinstance(node, Element) and node.tag == "li":
            BULLET = HSTEP * 0.75
            bullet_top = self.y + HSTEP * 0.5
            cmds.append(DrawRect(
                self.x + HSTEP, bullet_top,
                self.x + HSTEP + BULLET, bullet_top + BULLET,
                "black"))

        if len(self.node) == 1 and isinstance(node, Element) and node.tag == "nav" and \
                node.attributes.get("class") == "links":
            x2, y2 = self.x + self.width, self.y + self.height
            rect = DrawRect(self.x, self.y, x2, y2, "lightgray")
            cmds.append(rect)

        if self.layout_mode() == "inline":
            for x, y, word, font in self.display_list:
                cmds.append(DrawText(x, y, word, font))

        return cmds

    def __repr__(self):
        return "BlockLayout[{}](x={}, y={}, width={}, height={}, node={})".format(
            self.layout_mode(), self.x, self.y, self.width, self.height, self.node[0])

class DocumentLayout:
    def __init__(self, node):
        self.node = node
        self.parent = None
        self.previous = None
        self.children = []

    def layout(self,WIDTH):
        child = BlockLayout(self.node, self, None)
        self.children.append(child)

        self.width = WIDTH - 2*HSTEP
        self.x = HSTEP
        self.y = VSTEP
        child.layout()
        self.height = child.height

    def paint(self):
        return []

    def __repr__(self):
        return "DocumentLayout()"

class DrawText:
    def __init__(self, x1, y1, text, font):
        self.top = y1
        self.left = x1
        self.text = text
        self.font = font

        self.bottom = y1 + font.metrics("linespace")

    def execute(self, scroll, canvas):
        canvas.create_text(
            self.left, self.top - scroll,
            text=self.text,
            font=self.font,
            fill="black",
           anchor='nw')

    def __repr__(self):
        return "DrawText(top={} left={} bottom={} text={} font={})".format(
            self.top, self.left, self.bottom, self.text, self.font)

class DrawRect:
    def __init__(self, x1, y1, x2, y2, color):
        self.top = y1
        self.left = x1
        self.bottom = y2
        self.right = x2
        self.color = color

    def execute(self, scroll, canvas):
        canvas.create_rectangle(
            self.left, self.top - scroll,
            self.right, self.bottom - scroll,
            width=0,
            fill=self.color)

    def __repr__(self):
        return "DrawRect(top={} left={} bottom={} right={} color={})".format(
            self.top, self.left, self.bottom, self.right, self.color)

def paint_tree(layout_object, display_list):
    display_list.extend(layout_object.paint())

    for child in layout_object.children:
        paint_tree(child, display_list)


