from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse


class ProductPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_name = False
        self.in_image = False
        self.in_row = False
        self.in_cell = False
        self.cells = []
        self.current = []
        self.name = []
        self.image = None
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "h1" and "product-name" in classes:
            self.in_name = True
        if tag == "figure" and "product-image" in classes:
            self.in_image = True
        if tag == "img" and self.in_image and not self.image:
            url = urljoin("https://go-upc.com/", attrs.get("src", ""))
            if urlparse(url).scheme == "https":
                self.image = url
        if tag == "tr":
            self.in_row = True
            self.cells = []
        if tag == "td" and self.in_row:
            self.in_cell = True
            self.current = []

    def handle_data(self, data):
        if self.in_name:
            self.name.append(data)
        if self.in_cell:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "h1":
            self.in_name = False
        if tag == "figure":
            self.in_image = False
        if tag == "td" and self.in_cell:
            self.cells.append(" ".join("".join(self.current).split()))
            self.in_cell = False
        if tag == "tr" and self.in_row:
            if len(self.cells) >= 2:
                self.fields[self.cells[0].lower()] = self.cells[1]
            self.in_row = False

    def product(self, code):
        name = " ".join("".join(self.name).split())
        if not name:
            return None
        return {"codigo": code, "nombre": name, "marca": self.fields.get("brand", ""),
                "categoria": self.fields.get("category", ""), "ean": self.fields.get("ean", ""),
                "imagen_url": self.image}
