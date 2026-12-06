import sys
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
        'link', 'meta', 'source', 'track', 'wbr', 'path', 'circle', 'use'}


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append('stray </%s> at %s' % (tag, self.getpos()))
            return
        t, pos = self.stack.pop()
        if t != tag:
            self.errors.append('expected </%s> opened at %s, got </%s> at %s'
                               % (t, pos, tag, self.getpos()))


ok = True
for f in sys.argv[1:]:
    p = P()
    with open(f) as fp:
        p.feed(fp.read())
    for t, pos in p.stack:
        p.errors.append('unclosed <%s> opened at %s' % (t, pos))
    print(f, 'OK' if not p.errors else 'PROBLEMS')
    for e in p.errors[:10]:
        print('   ', e)
        ok = False

sys.exit(0 if ok else 1)
