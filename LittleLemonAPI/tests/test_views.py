from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from LittleLemonAPI.models import Cart, Order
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
