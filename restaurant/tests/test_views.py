from restaurant.models import Booking, Menu , Category
from django.test import TestCase , Client
from django.urls import reverse


class TestHomeView(TestCase):
    def setUp(self):
        self.client =  Client()
            
    def test_home_view(self):
        response = self.client.get(reverse('home')) 
        self.assertEqual(response.status_code, 200)  
        self.assertTemplateUsed(response, 'index.html') 




class TestAboutView(TestCase):
    def setUp(self):
        self.client = Client()
    
    def test_about_view(self):
        response = self.client.get(reverse('about')) 
        self.assertEqual(response.status_code, 200)  
        self.assertTemplateUsed(response, 'about.html') 




class TestMenuView(TestCase) :
    def setUp(self):
        self.client= Client()
        
        self.category= Category.objects.create(slug = "drin",title= "Drin") #category for menu
        self.menu = Menu.objects.create( title = "test" , price =22, featured = True, category= self.category)
        
    def test_menu_view(self):
        response= self.client.get(reverse("menu"))
        self.assertEqual(response.status_code,200)
        self.assertTemplateUsed(response,"menu.html")
        self.assertContains(response,"test")


    def test_prices_have_two_decimals(self):
        for url in (reverse("menu"), reverse("menu_item", args=[self.menu.pk])):
            response = self.client.get(url)
            self.assertContains(response, "$22.00")
            self.assertNotContains(response, "$22.00.00")

    def test_unknown_menu_item_is_not_found(self):
        self.assertEqual(self.client.get(reverse("menu_item", args=[999])).status_code, 404)


class TestBookingPages(TestCase):
    def test_wrong_date_is_a_bad_request(self):
        self.assertEqual(self.client.get(reverse("bookings"), {"date": "tomorrow"}).status_code, 400)

    def test_booking_must_be_json(self):
        for body in ("no json", "[]"):
            response = self.client.post(reverse("book"), body, content_type="application/json")
            self.assertEqual(response.status_code, 400)

    def test_booking_and_sign_in_need_the_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        for name in ("book", "sign_in"):
            self.assertEqual(client.post(reverse(name)).status_code, 403)
