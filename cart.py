class Cart:
    def __init__(self):
        self.items = []

    def add_item(self, product):
        for item in self.items:
            if item["product_id"] == product["id"]:
                item["qty"] += 1
                return
        self.items.append({
            "product_id": product["id"],
            "name": product["name"],
            "barcode": product.get("barcode") or "",
            "qty": 1,
            "price_unit": product["list_price"],
            "list_price": product["list_price"],
        })

    def update_qty(self, index, qty):
        if 0 <= index < len(self.items):
            if qty <= 0:
                self.items.pop(index)
            else:
                self.items[index]["qty"] = qty

    def update_price(self, index, price_unit):
        if 0 <= index < len(self.items):
            self.items[index]["price_unit"] = price_unit

    def remove_item(self, index):
        if 0 <= index < len(self.items):
            self.items.pop(index)

    def get_total(self):
        return sum(item["qty"] * item["price_unit"] for item in self.items)

    def clear(self):
        self.items.clear()

    def add_item_custom(self, product, qty, price_unit):
        """Agrega un item con cantidad y precio específicos."""
        for item in self.items:
            if item["product_id"] == product["id"]:
                item["qty"] += qty
                return
        self.items.append({
            "product_id": product["id"],
            "name": product["name"],
            "barcode": product.get("barcode") or "",
            "qty": qty,
            "price_unit": price_unit,
            "list_price": product["list_price"],
        })

    def get_lines(self):
        return [
            {
                "product_id": item["product_id"],
                "product_uom_qty": item["qty"],
                "price_unit": item["price_unit"],
                "list_price": item.get("list_price", item["price_unit"]),
            }
            for item in self.items
        ]
