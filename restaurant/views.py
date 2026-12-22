from .forms import BookingForm
from django.core import serializers
from .models import Booking, Menu
from datetime import datetime
from django.http import JsonResponse ,HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
import json
from django.contrib.auth import authenticate, login



# Create your views here.
def home(request):

    return render(request, 'index.html')


def about(request):
    return render(request, 'about.html')




def menu(request):
    menu_data = Menu.objects.all()
    return render(request, 'menu.html', {"menu": menu_data}) 




def display_menu_item(request, pk=None): 
    if pk: 
        menu_item = get_object_or_404(Menu, pk=pk)
    else: 
        menu_item = "" 
    return render(request, 'menu_item.html', {"menu_item": menu_item}) 



def reservations(request):
    bookings = Booking.objects.all()
    booking_json = serializers.serialize('json', bookings)
    return render(request, 'bookings.html',{"bookings":booking_json})





def bookings(request):
    date = request.GET.get('date', datetime.today().strftime('%Y-%m-%d'))
    try:
        datetime.strptime(date, '%Y-%m-%d')
    except ValueError:
        return JsonResponse({'error': 'date must look like 2030-01-31'}, status=400)
    bookings = Booking.objects.filter(reservation_date=date)
    booking_json = serializers.serialize('json', bookings)
    return JsonResponse({'data': booking_json})


    
def book(request):
    form = BookingForm()
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return JsonResponse({'error': 'Send the booking as JSON'}, status=400)
        form = BookingForm(data)
        if form.is_valid():
            form.save()
            return JsonResponse({'message': 'Booking successful'}, status=201)
        return JsonResponse({'error': 'Invalid form data', 'details': form.errors}, status=400)
    context = {'form':form}
    return render(request, 'book.html', context)



def sign_in(request):
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is None:
            error = "Invalid username or password."
        elif user.is_staff:
            error = 'Staff not authorized to login'
        else:
            login(request, user)
            return HttpResponseRedirect('/')  # Redirect to home on success

    return render(request, 'sign_in.html', {'error': error})