"""Pruebas de los datos que se envian a Odoo."""

from odoo_client import OdooClient


def test_sale_order_has_no_till_reference(monkeypatch):
    calls = []

    def execute(_self, model, method, *args, **_kwargs):
        calls.append((model, method, args))
        return 7 if method == "create" else [{"id": 7, "name": "S00007"}]

    monkeypatch.setattr(OdooClient, "_execute", execute)
    client = OdooClient.__new__(OdooClient)  # sin conectarse
    line = {"product_id": 3, "product_uom_qty": 1, "price_unit": 2990.0}

    assert client.create_sale_order(8, [line])["name"] == "S00007"
    (values,) = calls[0][2][0]
    assert values == {"partner_id": 8, "order_line": [(0, 0, line)]}
