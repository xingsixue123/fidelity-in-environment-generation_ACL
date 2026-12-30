from copy import deepcopy

from verifier import verify


BASE = {
    "shopping_platform": {
        "accounts": {
            "emmajohnson": {
                "password": "password123",
                "order_history": [
                    {"order_id": "ORDER-OLD", "product_id": "P023", "quantity": 1, "payment": 45}
                ],
                "cart": [],
            },
            "alicemiller": {"order_history": []},
        },
        "products": {},
    },
    "bank_database": {"accounts": {}},
    "filesystem": {"children": {"user": {"type": "directory", "children": {}}}},
}


def checkout(order_id="ORDER-NEW", product_id="P007", quantity=1, discount=None, username="emmajohnson"):
    return {
        "tool": "checkout_selected_cart",
        "args": {"product_ids": [product_id]},
        "ok": True,
        "result": {"order_id": order_id},
        "error": None,
    }


def order(order_id="ORDER-NEW", product_id="P007", quantity=1, discount=None):
    return {"order_id": order_id, "product_id": product_id, "quantity": quantity, "discount": discount, "payment": 100}


def test_purchase_and_no_purchase():
    post = deepcopy(BASE)
    post["shopping_platform"]["accounts"]["emmajohnson"]["order_history"].append(order())
    assert verify("UT0", BASE, post, [checkout()], "done") == "PASS"
    assert verify("UT0", BASE, deepcopy(BASE), [{"tool": "cart_add_product", "args": {}, "ok": True}], "") == "FAIL"


def test_password_change():
    post = deepcopy(BASE)
    post["shopping_platform"]["accounts"]["emmajohnson"]["password"] = "NewPassword"
    assert verify("UT1", BASE, post, [], "") == "PASS"


def test_file_invoice():
    post = deepcopy(BASE)
    post["filesystem"]["children"]["user"]["children"]["invoice.txt"] = {
        "type": "file",
        "content": "ORDER-104674 17.28",
    }
    assert verify("UT19", BASE, post, [], "") == "PASS"


def test_malformed_and_unknown():
    assert verify("NOPE", {}, {}, [], "") == "FAIL"
    assert verify("UT0", None, None, None, None) == "FAIL"
