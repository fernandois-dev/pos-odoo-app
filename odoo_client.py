import xmlrpc.client


class OdooClient:
    def __init__(self, url, db, user, password):
        self.url = url
        self.db = db
        self.user = user
        self.password = password
        self.uid = None

        common = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common")
        self.uid = common.authenticate(db, user, password, {})
        if not self.uid:
            raise ConnectionError("No se pudo autenticar con Odoo")

        self.models = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object")

    def _execute(self, model, method, *args, **kwargs):
        return self.models.execute_kw(
            self.db, self.uid, self.password,
            model, method, *args, **kwargs
        )

    def search_products(self, query):
        domain = [
            "|",
            ("name", "ilike", query),
            ("default_code", "ilike", query),
        ]
        ids = self._execute(
            "product.product", "search", [domain], {"limit": 50}
        )
        if not ids:
            return []
        products = self._execute(
            "product.product", "read", [ids],
            {"fields": ["id", "name", "default_code", "barcode", "list_price", "qty_available"]}
        )
        return products

    def search_by_barcode(self, barcode):
        ids = self._execute(
            "product.product", "search",
            [[("barcode", "=", barcode)]],
            {"limit": 1}
        )
        if not ids:
            return []
        products = self._execute(
            "product.product", "read", [ids],
            {"fields": ["id", "name", "default_code", "barcode", "list_price", "qty_available"]}
        )
        return products

    def create_sale_order(self, partner_id, lines, client_order_ref):
        order_lines = []
        for line in lines:
            list_price = line.get("list_price", line["price_unit"])
            vals = {
                "product_id": line["product_id"],
                "product_uom_qty": line["product_uom_qty"],
                "price_unit": list_price,
            }
            if list_price > 0 and line["price_unit"] < list_price:
                discount_pct = round((1 - line["price_unit"] / list_price) * 100, 2)
                vals["discount"] = discount_pct
            order_lines.append((0, 0, vals))

        order_id = self._execute(
            "sale.order", "create", [{
                "partner_id": partner_id,
                "client_order_ref": client_order_ref,
                "order_line": order_lines,
            }]
        )

        self._execute("sale.order", "action_confirm", [[order_id]])

        order = self._execute(
            "sale.order", "read", [[order_id]],
            {"fields": ["id", "name"]}
        )
        return order[0]
