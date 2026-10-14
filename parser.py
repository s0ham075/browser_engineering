"""
HTML tokenizer: turns a response body into a stream of Text and Tag tokens.
"""

class Text:
    def __init__(self, text, parent):
        self.children = []
        self.parent = parent
        self.text = text.replace("&lt;", "<").replace("&gt;", '>')
    def __repr__(self):
        return repr(self.text)

class Element:
    def __init__(self, tag, attributes, parent):
        self.tag = tag
        self.children = []
        self.parent = parent
        self.attributes = attributes
    def __repr__(self):
        return "<" + self.tag + ">"


class HTMLParser:
    HEAD_TAGS = [
        "base", "basefont", "bgsound", "noscript",
        "link", "meta", "title", "style", "script",
    ]

    AUTOCLOSE_TAGS = ["p", "li"]

    FORMATTING_TAGS = ["b", "i", "em", "strong", "u", "small", "sup", "sub"]

    def __init__(self, body):
        self.body = body
        self.unfinished = []
        self.SELF_CLOSING_TAGS = [
            "area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr",
        ]

    def implicit_tags(self, tag):
        while True:
            open_tags = [node.tag for node in self.unfinished]
            if open_tags == [] and tag != "html":
                self.add_tag("html")
            elif open_tags == ["html"] \
                 and tag not in ["head", "body", "/html"]:
                if tag in self.HEAD_TAGS:
                    self.add_tag("head")
                else:
                    self.add_tag("body")
            elif open_tags == ["html", "head"] and \
                 tag not in ["/head"] + self.HEAD_TAGS:
                self.add_tag("/head")
            else:
                break


    def get_attributes(self, text):
        tag, _, rest = text.partition(" ")
        tag = tag.casefold()
        attributes = {}
        text = ""
        in_quote = False
        quote = None
        attr = None
        for c in rest:
            if not in_quote and c == "=":
                attr = text
                text = ""
                continue
            if not in_quote and (c == "'" or c == '"'):
                in_quote = True
                quote = c
                continue
            if in_quote:
                if c == quote:
                    in_quote = False
                    quote = None
                    continue
                text += c
                continue
            if not in_quote and c == " ":
                attributes[attr] = text
                attr = None
                text = ""
                continue
            text += c
        if attr is not None:
            attributes[attr] = text
        return tag, attributes

    def add_text(self, text):
        if text.isspace():return 
        self.implicit_tags(None)
        parent = self.unfinished[-1]
        node = Text(text, parent)
        parent.children.append(node)

    def pop_element(self):
        node = self.unfinished.pop()
        if self.unfinished:
            parent = self.unfinished[-1]
            parent.children.append(node)
        return node

    def add_tag(self,text):
        if text.startswith("!"): return
        self.implicit_tags(text)
        if text.isspace():return 
        text, attributes = self.get_attributes(text)

        if text.startswith('/'):
            if len(self.unfinished) == 1: return
            closing = text[1:]
            if closing in self.AUTOCLOSE_TAGS and self.unfinished[-1].tag != closing: return
            if closing == self.unfinished[-1].tag:
                self.pop_element()
            else:
                is_present = False
                for elm in self.unfinished:
                    if elm.tag == closing:
                        is_present = True
                        break
                popped = []
                if is_present:
                    while len(self.unfinished) > 1 \
                        and self.unfinished[-1].tag != closing:
                        popped.append(self.pop_element())

                    if len(self.unfinished) > 1:
                        self.pop_element()

                        if closing in self.FORMATTING_TAGS:
                            for old in reversed(popped):
                                parent = self.unfinished[-1]
                                node = Element(old.tag, old.attributes, parent)
                                self.unfinished.append(node)

        elif text in self.SELF_CLOSING_TAGS:
            parent = self.unfinished[-1] if len(self.unfinished) >=1 else None
            node = Element(text,attributes, parent)
            parent.children.append(node)
        else:
            parent = self.unfinished[-1] if len(self.unfinished) >=1 else None
            if text in self.AUTOCLOSE_TAGS and parent.tag == text:
                if len(self.unfinished) == 1: return
                self.pop_element()
            node = Element(text,attributes, parent)
            self.unfinished.append(node)

    def finish(self):
        if not self.unfinished:
            self.implicit_tags(None)
        while len(self.unfinished) > 1:
            self.pop_element()

        return self.unfinished.pop()
    

    def parse(self):
        text = ""
        in_tag = False
        in_comment = False
        in_script = False
        in_quote = False
        quote = None
        for i, c in enumerate(self.body):
            if in_tag and (c == '"' or c == "'") and not in_quote:
               in_quote = True 
               quote = c
               text+=c 
               continue
            
            if in_quote:
                if c == quote:
                    in_quote = False
                    quote = None
                text += c
                continue

            if in_comment:
                if c == ">" and text.endswith("--"):
                    in_comment = False
                    text = ""
                else:
                    text += c
                continue
            if in_script:
                if c == ">" and text.endswith("</script"):
                    in_script = False
                    self.add_tag("/script")
                    text = ""
                else:
                    text += c
                continue
            elif c == "<":
                if text:
                    self.add_text(text)
                    text = ""

                if self.body[i:i + 4] == "<!--":
                    in_comment = True
                    text = ""
                else:
                    in_tag = True
            elif c == ">":
                in_tag = False
                if text.split() and text.split()[0].casefold() == "script":
                    in_script = True
                self.add_tag(text)
                text = ""
            else:
                text += c
        if not in_tag and text:
            self.add_text(text)

        tree = self.finish()
        print_tree(tree)
        return tree


def print_tree(node, indent=0):
    print(" " * indent, node)
    for child in node.children:
        print_tree(child, indent + 2)
