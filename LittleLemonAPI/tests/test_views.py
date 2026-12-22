from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from LittleLemonAPI.models import Cart, Order, OrderItem
from restaurant.models import Booking, Category, Menu


class CartAndOrderTests(TestCase):
    def setUp(self):
        cache.clear()  # throttling counts requests in the cache
        self.customer = User.objects.create_user(username="customer", password="ABC123789")
        category = Category.objects.create(slug="main", title="Main")
        self.item = Menu.objects.create(title="Pasta", price="10.00", featured=False, category=category)
        self.client = APIClient()
        self.client.force_authenticate(self.customer)

    def add_to_cart(self, quantity):
        return self.client.post(f"/api/users/carts/menu-item/{self.item.id}/", {"quantity": quantity})

    def test_adding_an_item_twice_updates_the_cart_price(self):
        self.add_to_cart(1)
        response = self.add_to_cart(2)
        self.assertEqual(response.status_code, 201)
        self.assertEqual((response.data["quantity"], response.data["price"]), (3, "30.00"))

    def test_order_total_counts_the_quantity_once(self):
        self.add_to_cart(3)
        response = self.client.post("/api/orders/")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["Total Price"], 30)
        self.assertEqual(response.data["order"]["items"][0]["price"], "30.00")
        self.assertFalse(Cart.objects.exists())

    def test_cart_can_be_emptied(self):
        self.add_to_cart(1)
        self.assertEqual(self.client.delete("/api/users/carts/me/flush/").status_code, 200)
        self.assertFalse(Cart.objects.exists())

    def test_customer_sees_only_their_own_orders(self):
        other = User.objects.create_user(username="other", password="ABC123789")
        order = Order.objects.create(user=other)
        self.assertEqual(self.client.get(f"/api/orders/{order.id}/").status_code, 400)

    def test_cart_refuses_quantities_that_make_no_sense(self):
        for quantity in ("abc", 0, -3, 1000):
            with self.subTest(quantity=quantity):
                self.assertEqual(self.add_to_cart(quantity).status_code, 400)
        self.assertFalse(Cart.objects.exists())

    def test_unknown_menu_item_is_not_found(self):
        self.assertEqual(self.client.get("/api/menu-items/999/").status_code, 404)
        self.customer.groups.add(Group.objects.create(name="manager"))
        self.assertEqual(self.client.put("/api/menu-items/999/", {}).status_code, 404)
        self.assertEqual(self.client.delete("/api/menu-items/999/").status_code, 404)

    def test_category_with_items_cannot_be_deleted(self):
        self.customer.groups.add(Group.objects.create(name="manager"))
        response = self.client.delete("/api/categories/", {"slug": "main"})
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Category.objects.filter(slug="main").exists())

    def test_order_status_must_be_0_or_1(self):
        self.customer.groups.add(Group.objects.create(name="delivery-crew"))
        order = Order.objects.create(user=self.customer, delivery_crew=self.customer)
        self.assertEqual(self.client.patch(f"/api/orders/{order.id}/", {"order_status": 5}).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/orders/{order.id}/", {"order_status": 1}).status_code, 200)

    def test_failed_item_swap_keeps_the_old_item(self):
        self.add_to_cart(1)
        order_id = self.client.post("/api/orders/").data["order"]["id"]
        other = Menu.objects.create(title="Soup", price="5.00", featured=False, category=self.item.category)
        for new_item_id, quantity, expected in ((999, 1, 404), (other.id, 0, 400), (other.id, 5000, 400)):
            with self.subTest(new_item_id=new_item_id, quantity=quantity):
                payload = {"old_item_id": self.item.id, "new_item_id": new_item_id, "quantity": quantity}
                self.assertEqual(self.client.put(f"/api/orders/{order_id}/", payload).status_code, expected)
                self.assertTrue(OrderItem.objects.filter(order_id=order_id, menuitem=self.item).exists())

    def test_only_managers_can_add_menu_items(self):
        payload = {"title": "Soup", "price": "5.00", "featured": False, "category": "main"}
        self.assertEqual(self.client.post("/api/menu-items/", payload).status_code, 403)
        self.customer.groups.add(Group.objects.create(name="manager"))
        self.assertEqual(self.client.post("/api/menu-items/", payload).status_code, 201)


class BookingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        Booking.objects.create(first_name="Mona", reservation_date="2030-01-01", reservation_slot=10)

    def test_only_staff_can_delete_bookings(self):
        self.assertEqual(self.client.delete("/api/book/", {"first_name": "Mona"}).status_code, 403)
        self.assertTrue(Booking.objects.exists())
        self.client.force_authenticate(User.objects.create_user(username="staff", password="ABC123789", is_staff=True))
        self.client.delete("/api/book/", {"first_name": "Mona"})
        self.assertFalse(Booking.objects.exists())

    def test_reservations_page_escapes_names(self):
        Booking.objects.create(first_name="</script>O'Brien", reservation_date="2030-01-02", reservation_slot=10)
        self.assertNotContains(self.client.get("/reservations/"), "</script>O'Brien")
