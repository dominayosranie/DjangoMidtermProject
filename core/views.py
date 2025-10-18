import re
import json
import os
import bcrypt
import pyotp
import qrcode
from io import BytesIO
from django.shortcuts import render, redirect
from django.contrib import messages
from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.http import HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.utils import timezone
import base64
import urllib.parse
import requests
import smtplib
from email.mime.text import MIMEText


def home(request):
    return render(request, 'home.html')


def facebook_login(request):
    if not settings.FACEBOOK_APP_ID or not settings.FACEBOOK_REDIRECT_URI:
        return HttpResponseBadRequest('Facebook is not configured')
    params = {
        'client_id': settings.FACEBOOK_APP_ID,
        'redirect_uri': settings.FACEBOOK_REDIRECT_URI,
        'scope': 'email,public_profile',
        'response_type': 'code',
    }
    url = 'https://www.facebook.com/v19.0/dialog/oauth?' + urllib.parse.urlencode(params)
    return HttpResponseRedirect(url)


def facebook_callback(request):
    code = request.GET.get('code')
    if not code:
        messages.error(request, 'Facebook authentication failed: missing code')
        return HttpResponseRedirect('/')
    token_url = 'https://graph.facebook.com/v19.0/oauth/access_token'
    data = {
        'client_id': settings.FACEBOOK_APP_ID,
        'client_secret': settings.FACEBOOK_APP_SECRET,
        'redirect_uri': settings.FACEBOOK_REDIRECT_URI,
        'code': code,
    }
    try:
        token_resp = requests.get(token_url, params=data, timeout=10)
        token_resp.raise_for_status()
        access_token = token_resp.json().get('access_token')
        if not access_token:
            messages.error(request, 'Facebook authentication failed: no access token')
            return HttpResponseRedirect('/')
        profile_resp = requests.get(
            'https://graph.facebook.com/v19.0/me',
            params={'fields': 'id,name,email,picture', 'access_token': access_token},
            timeout=10,
        )
        profile_resp.raise_for_status()
        profile = profile_resp.json()
        request.session['fb_profile'] = profile
        
        # Store login history for Facebook login in file
        data = load_data()
        login_history = data.get('login_history', [])
        
        # Get Facebook user identifier
        fb_username = f"fb_{profile.get('id', 'unknown')}"
        
        # Initialize page visits for Facebook user
        page_visits = data.get('page_visits', {})
        if fb_username not in page_visits:
            page_visits[fb_username] = {
                'catfacts': 0,
                'restapi': 0,
                'cipher': 0,
                'jokes': 0
            }
        
        login_entry = {
            'username': profile.get('name', 'Facebook User'),
            'login_type': 'facebook',
            'login_time': timezone.now().isoformat(),
            'session_id': request.session.session_key,
            'fb_id': profile.get('id')
        }
        login_history.insert(0, login_entry)  # Add to beginning
        # Keep only last 5 login sessions
        login_history = login_history[:5]
        
        # Save updated data
        save_data(data['users'], data['blocked_users'], data['login_attempts'], login_history, page_visits)
        
        messages.success(request, 'Facebook login successful')
        return redirect('dashboard')
    except requests.RequestException:
        messages.error(request, 'Facebook authentication failed: network error')
        return HttpResponseRedirect('/')


DB_FILE = os.path.join(os.path.dirname(__file__), "users.json")

# RESTORED ORIGINAL PAGE VISIT TRACKING SYSTEM
def _track_page_visit(request, page_name):
    """Track page visits for the current user"""
    current_user = request.session.get('user')
    fb_profile = request.session.get('fb_profile')
    
    # Determine user identifier
    user_id = None
    if current_user:
        user_id = current_user
    elif fb_profile:
        user_id = f"fb_{fb_profile.get('id', 'unknown')}"
    
    if not user_id:
        print(f"DEBUG: No user_id found for page visit tracking: {page_name}")
        return
    
    print(f"DEBUG: Tracking page visit for user {user_id}, page: {page_name}")
    
    data = load_data()
    page_visits = data.get('page_visits', {})
    
    if user_id not in page_visits:
        page_visits[user_id] = {
            'catfacts': 0,
            'restapi': 0,
            'cipher': 0,
            'jokes': 0
        }
        print(f"DEBUG: Initialized page visits for user {user_id}")
    
    if page_name not in page_visits[user_id]:
        page_visits[user_id][page_name] = 0
    
    old_count = page_visits[user_id][page_name]
    page_visits[user_id][page_name] += 1
    new_count = page_visits[user_id][page_name]
    
    print(f"DEBUG: Page visit count for {user_id} - {page_name}: {old_count} -> {new_count}")
    
    # Save updated data
    save_data(data['users'], data['blocked_users'], data['login_attempts'], data['login_history'], page_visits)
    print(f"DEBUG: Saved page visits data to database")

def load_data():
    if os.path.exists(DB_FILE) and os.path.getsize(DB_FILE) > 0:
        with open(DB_FILE, "r") as f:
            try:
                data = json.load(f)
                if not isinstance(data, dict):
                    return {"users": {}, "blocked_users": {}, "login_attempts": {}, "login_history": [], "page_visits": {}}
                
                # Ensure required fields exist
                if "login_history" not in data:
                    data["login_history"] = []
                if "page_visits" not in data:
                    data["page_visits"] = {}
                
                return data
            except json.JSONDecodeError:
                return {"users": {}, "blocked_users": {}, "login_attempts": {}, "login_history": [], "page_visits": {}}
    return {"users": {}, "blocked_users": {}, "login_attempts": {}, "login_history": [], "page_visits": {}}


def save_data(users, blocked_users, login_attempts, login_history=None, page_visits=None):
    # Load existing data to preserve any fields not being updated
    existing_data = load_data()
    
    data = {
        "users": users,
        "blocked_users": blocked_users,
        "login_attempts": login_attempts,
        "login_history": login_history if login_history is not None else existing_data.get('login_history', []),
        "page_visits": page_visits if page_visits is not None else existing_data.get('page_visits', {})
    }
    
    # Create backup before saving
    backup_file = DB_FILE + ".backup"
    if os.path.exists(DB_FILE):
        import shutil
        shutil.copy2(DB_FILE, backup_file)
        print(f"DEBUG: Created backup at {backup_file}")
    
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)
    
    print(f"DEBUG: Data saved successfully with page_visits: {page_visits}")


# System restored to original page_visits functionality


def validate_password(password):
    if len(password) < 8:
        return False
    if not re.search(r"[A-Za-z]", password):
        return False
    if not re.search(r"[0-9]", password):
        return False
    if not re.search(r"[^A-Za-z0-9]", password):
        return False
    return True


def register(request):
    qr_data = None
    if request.method == "POST":
        username = request.POST["username"]
        password = request.POST["password"]
        email = request.POST["email"]

        data = load_data()
        users = data.get("users", {})
        blocked_users = data.get("blocked_users", {})
        login_attempts = data.get("login_attempts", {})

        if len(username) < 6:
            messages.error(request, "⚠️ Username must be at least 6 characters long.")
            return render(request, "register.html", {
                "username": username,
                "email": email
            })

        if username in users:
            messages.error(request, "⚠️ Username already exists!")
            return render(request, "register.html", {
                "username": username,
                "email": email
            })

        if not validate_password(password):
            messages.error(
                request,
                "❌ Password must be at least 8 characters long, include letters, numbers, and a special character."
            )
            return render(request, "register.html", {
                "username": username,
                "email": email
            })

        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        secret = pyotp.random_base32()

        users[username] = {
            "password": hashed_pw,
            "email": email,
            "secret": secret
        }
        blocked_users[username] = False
        login_attempts[username] = 0
        
        # Initialize page visits for new user
        page_visits = data.get('page_visits', {})
        page_visits[username] = {
            'catfacts': 0,
            'restapi': 0,
            'cipher': 0,
            'jokes': 0
        }
        
        save_data(users, blocked_users, login_attempts, data.get('login_history', []), page_visits)

        uri = pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="OTP Authentication")
        qr = qrcode.make(uri)
        buffer = BytesIO()
        qr.save(buffer, format="PNG")
        qr_data = base64.b64encode(buffer.getvalue()).decode()

        messages.success(request, f"✅ Account for {username} created successfully! Scan the QR code below.")

        return render(request, "register.html", {
            "username": username,
            "email": email,
            "qr_data": qr_data
        })

    return render(request, "register.html")


def login_view(request):
    data = load_data()
    users = data.get("users", {})
    blocked_users = data.get("blocked_users", {})
    login_attempts = data.get("login_attempts", {})

    step = "credentials"

    if request.method == "POST":
        if "step" in request.POST and request.POST["step"] == "otp":
            username = request.session.get("pending_user")
            otp = request.POST.get("otp")

            if not username or username not in users:
                messages.error(request, "⚠️ Session expired. Please login again.")
                return redirect("login")

            user = users[username]
            secret = user.get("secret")
            totp = pyotp.TOTP(secret)

            if not otp or not totp.verify(otp):
                messages.error(request, "❌ Invalid OTP, please try again.")
                step = "otp"
            else:
                request.session["user"] = username
                request.session.pop("pending_user", None)
                
                # Store login history in file
                data = load_data()
                login_history = data.get('login_history', [])
                
                login_entry = {
                    'username': username,
                    'login_type': 'registered',
                    'login_time': timezone.now().isoformat(),
                    'session_id': request.session.session_key
                }
                login_history.insert(0, login_entry)  # Add to beginning
                # Keep only last 5 login sessions
                login_history = login_history[:5]
                
                # Save login data
                save_data(data['users'], data['blocked_users'], data['login_attempts'], login_history, data.get('page_visits', {}))
                
                messages.success(request, f"🎉 Welcome {username}, login successful!")
                return redirect("dashboard")

        else:
            username = request.POST.get("username")
            password = request.POST.get("password")

            if username not in users:
                messages.error(request, "❌ User does not exist. Please register first.")
                return render(request, "login.html", {"step": "credentials"})

            if blocked_users.get(username):
                messages.error(request, "❌ This account is blocked!")
                return render(request, "login.html", {"step": "credentials"})

            user = users[username]

            if not bcrypt.checkpw(password.encode("utf-8"), user["password"].encode("utf-8")):
                login_attempts[username] = login_attempts.get(username, 0) + 1
                if login_attempts[username] >= 3:
                    blocked_users[username] = True
                    messages.error(request, "❌ Too many attempts! User is now blocked.")
                else:
                    messages.error(
                        request,
                        f"❌ Wrong password. Attempts left: {3 - login_attempts[username]}"
                    )
                save_data(users, blocked_users, login_attempts, data.get('login_history', []), data.get('page_visits', {}))
                return render(request, "login.html", {"step": "credentials"})

            request.session["pending_user"] = username
            step = "otp"
            messages.info(request, "✅ Password correct. Please enter your OTP code.")

    return render(request, "login.html", {"step": step})


# OLD FUNCTION REMOVED - Now using independent page_visits.json system


def dashboard(request):
    # Get login history from file
    data = load_data()
    login_history = data.get('login_history', [])
    login_attempts = data.get('login_attempts', {})
    page_visits = data.get('page_visits', {})
    
    # Get current user's login attempts
    current_user = request.session.get('user')
    fb_profile = request.session.get('fb_profile')
    
    # Determine user identifier
    user_id = None
    if current_user:
        user_id = current_user
    elif fb_profile:
        user_id = f"fb_{fb_profile.get('id', 'unknown')}"
    
    user_login_attempts = 0
    if current_user and current_user in login_attempts:
        user_login_attempts = login_attempts[current_user]
    
    # Get current user's page visits
    user_page_visits = {}
    if user_id and user_id in page_visits:
        user_page_visits = page_visits[user_id]
        print(f"DEBUG: Loaded page visits for {user_id}: {user_page_visits}")
    else:
        print(f"DEBUG: No page visits found for user {user_id}")
    
    
    # Ensure all pages have visit counts (default to 0)
    page_names = ['catfacts', 'restapi', 'cipher', 'jokes']
    for page in page_names:
        if page not in user_page_visits:
            user_page_visits[page] = 0
    
    context = {
        'login_history': json.dumps(login_history),
        'login_attempts': user_login_attempts,
        'page_visits': user_page_visits
    }
    return render(request, "dashboard.html", context)


def logout_view(request):
    django_logout(request)
    request.session.pop("user", None)
    request.session.pop("pending_user", None)
    # Clear recent cipher results and jokes data
    request.session.pop("recent_results", None)
    request.session.pop("recent_jokes", None)
    request.session.pop("form_data", None)
    messages.info(request, "You have been logged out.")
    return redirect("login")


def _atbash(text: str) -> str:
    alphabet = 'abcdefghijklmnopqrstuvwxyz'
    mapping = {c: alphabet[::-1][i] for i, c in enumerate(alphabet)}
    result_chars = []
    for ch in text:
        lower = ch.lower()
        if lower in mapping:
            enc = mapping[lower]
            result_chars.append(enc.upper() if ch.isupper() else enc)
        else:
            result_chars.append(ch)
    return ''.join(result_chars)


def _caesar(text: str, key: int) -> str:
    def shift_char(ch: str, shift: int) -> str:
        if 'a' <= ch <= 'z':
            return chr((ord(ch) - ord('a') + shift) % 26 + ord('a'))
        if 'A' <= ch <= 'Z':
            return chr((ord(ch) - ord('A') + shift) % 26 + ord('A'))
        return ch
    return ''.join(shift_char(c, key) for c in text)


def _vigenere(text: str, key: str) -> str:
    key_clean = ''.join([c.lower() for c in key if c.isalpha()])
    if not key_clean:
        return text
    result = []
    ki = 0
    for ch in text:
        if ch.isalpha():
            shift = ord(key_clean[ki % len(key_clean)]) - ord('a')
            if ch.isupper():
                base = ord('A')
            else:
                base = ord('a')
            enc = chr((ord(ch) - base + shift) % 26 + base)
            result.append(enc)
            ki += 1
        else:
            result.append(ch)
    return ''.join(result)


def cipher_home(request):
    # Track page visit
    _track_page_visit(request, 'cipher')
    
    if request.method == 'POST':
        # Check if this is a clear results request
        if request.POST.get('clear_results') == 'true':
            request.session['recent_results'] = {'atbash': [], 'caesar': [], 'vigenere': []}
            return redirect('cipher_home')
        
        ctype = request.POST.get('cipher_type')
        text = request.POST.get('text', '')
        
        # Store form data for persistence
        form_data = {
            'cipher_type': ctype,
            'text': text,
        }
        
        if ctype == 'atbash':
            cipher = _atbash(text)
            plain = _atbash(cipher)
            request.session['atbash'] = {"text": text, "cipher": cipher, "plain": plain, "type": "Atbash"}
        elif ctype == 'caesar':
            try:
                key = int(request.POST.get('caesar_key', '0'))
            except ValueError:
                key = 0
            cipher = _caesar(text, key)
            plain = _caesar(cipher, -key)
            request.session['caesar'] = {"text": text, "key": key, "cipher": cipher, "plain": plain, "type": "Caesar"}
            form_data['caesar_key'] = str(key)
        elif ctype == 'vigenere':
            key = request.POST.get('vigenere_key', '')
            cipher = _vigenere(text, key)
            # Decrypt: shift by inverse key
            inv_key = ''.join(chr((26 - (ord(c.lower()) - 97)) % 26 + 97) if c.isalpha() else c for c in key)
            plain = _vigenere(cipher, inv_key)
            request.session['vigenere'] = {"text": text, "key": key, "cipher": cipher, "plain": plain, "type": "Vigenère"}
            form_data['vigenere_key'] = key
        
        # Store form data in session
        request.session['form_data'] = form_data
        
        # Store recent results
        recent_results = request.session.get('recent_results', {'atbash': [], 'caesar': [], 'vigenere': []})
        
        if ctype == 'atbash':
            result_entry = {
                'text': text,
                'cipher': cipher,
                'plain': plain,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            recent_results['atbash'].insert(0, result_entry)
            recent_results['atbash'] = recent_results['atbash'][:5]  # Keep only last 5
        elif ctype == 'caesar':
            result_entry = {
                'text': text,
                'cipher': cipher,
                'plain': plain,
                'key': key,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            recent_results['caesar'].insert(0, result_entry)
            recent_results['caesar'] = recent_results['caesar'][:5]  # Keep only last 5
        elif ctype == 'vigenere':
            result_entry = {
                'text': text,
                'cipher': cipher,
                'plain': plain,
                'key': key,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            recent_results['vigenere'].insert(0, result_entry)
            recent_results['vigenere'] = recent_results['vigenere'][:5]  # Keep only last 5
        
        request.session['recent_results'] = recent_results
        return redirect('cipher_home')

    # Get results and form data
    atbash_result = request.session.pop('atbash', None)
    caesar_result = request.session.pop('caesar', None)
    vigenere_result = request.session.pop('vigenere', None)
    
    # Get form data for persistence
    form_data = request.session.pop('form_data', {})
    
    # Get recent results
    recent_results = request.session.get('recent_results', {'atbash': [], 'caesar': [], 'vigenere': []})
    
    context = {
        'atbash_result': atbash_result,
        'caesar_result': caesar_result,
        'vigenere_result': vigenere_result,
        'form_data': form_data,
        'recent_results': recent_results,
    }
    return render(request, 'cipher.html', context)


def catfacts_page(request):
    # Track page visit
    _track_page_visit(request, 'catfacts')
    return render(request, 'catfacts.html')


def catfacts_fact(request):
    try:
        resp = requests.get('https://catfact.ninja/fact', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        fact = data.get('fact') or 'No fact available right now.'
        return JsonResponse({"fact": fact})
    except requests.RequestException:
        return JsonResponse({"fact": "Unable to fetch a cat fact right now."}, status=502)


def send_cat_fact_email(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if not email:
            return JsonResponse({"success": False, "message": "Email address is required."})
        
        try:
            # Get cat fact
            resp = requests.get('https://catfact.ninja/fact', timeout=10)
            resp.raise_for_status()
            data = resp.json()
            fact = data.get('fact', 'No cat fact available right now.')
            
            # Email configuration from environment variables
            SMTP_SERVER = "smtp.gmail.com"
            SMTP_PORT = 587
            EMAIL_ADDRESS = os.getenv('EMAIL_ADDRESS', 'your-email@gmail.com')
            EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD', 'your-app-password')
            
            # Create email
            msg = MIMEText(f"🐱 Cat Fact of the Day!\n\n{fact}")
            msg["Subject"] = "🐱 Daily Cat Fact"
            msg["From"] = f"Cat Facts <{EMAIL_ADDRESS}>"
            msg["To"] = email
            
            # Send email
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                server.starttls()
                server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
                server.sendmail(EMAIL_ADDRESS, [email], msg.as_string())
            
            return JsonResponse({"success": True, "message": f"Cat fact sent to {email}!"})
            
        except requests.RequestException:
            return JsonResponse({"success": False, "message": "Unable to fetch cat fact."})
        except smtplib.SMTPException as e:
            return JsonResponse({"success": False, "message": f"Email sending failed: {str(e)}"})
        except Exception as e:
            return JsonResponse({"success": False, "message": f"Error: {str(e)}"})
    
    return JsonResponse({"success": False, "message": "Invalid request method."})


def restapi_page(request):
    # Track page visit
    _track_page_visit(request, 'restapi')
    return render(request, 'restapi.html')


def jokes_page(request):
    # Track page visit
    _track_page_visit(request, 'jokes')
    
    if request.method == 'POST':
        # Check if this is a clear jokes request
        if request.POST.get('clear_jokes') == 'true':
            request.session['recent_jokes'] = []
            return JsonResponse({"success": True})
        
        # Handle joke encryption
        joke_text = request.POST.get('joke_text', '')
        cipher_type = request.POST.get('cipher_type', '')
        caesar_key = request.POST.get('caesar_key', '0')
        vigenere_key = request.POST.get('vigenere_key', '')
        
        if not joke_text or not cipher_type:
            return JsonResponse({"success": False, "message": "Missing required data"})
        
        # Encrypt the joke
        if cipher_type == 'atbash':
            encrypted = _atbash(joke_text)
            decrypted = _atbash(encrypted)
            result_entry = {
                'text': joke_text,
                'encrypted': encrypted,
                'decrypted': decrypted,
                'cipher': cipher_type,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        elif cipher_type == 'caesar':
            try:
                key = int(caesar_key)
            except ValueError:
                key = 0
            encrypted = _caesar(joke_text, key)
            decrypted = _caesar(encrypted, -key)
            result_entry = {
                'text': joke_text,
                'encrypted': encrypted,
                'decrypted': decrypted,
                'cipher': cipher_type,
                'shift': key,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        elif cipher_type == 'vigenere':
            encrypted = _vigenere(joke_text, vigenere_key)
            # Decrypt: shift by inverse key
            inv_key = ''.join(chr((26 - (ord(c.lower()) - 97)) % 26 + 97) if c.isalpha() else c for c in vigenere_key)
            decrypted = _vigenere(encrypted, inv_key)
            result_entry = {
                'text': joke_text,
                'encrypted': encrypted,
                'decrypted': decrypted,
                'cipher': cipher_type,
                'key': vigenere_key,
                'timestamp': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        else:
            return JsonResponse({"success": False, "message": "Invalid cipher type"})
        
        # Store in session
        recent_jokes = request.session.get('recent_jokes', [])
        recent_jokes.insert(0, result_entry)
        recent_jokes = recent_jokes[:10]  # Keep only last 10
        request.session['recent_jokes'] = recent_jokes
        print(f"DEBUG: Saved recent_jokes to session: {recent_jokes}")  # Debug log
        
        return JsonResponse({
            "success": True,
            "encrypted": encrypted,
            "decrypted": decrypted,
            "recent_jokes": recent_jokes
        })
    
    # Get recent jokes from session
    recent_jokes = request.session.get('recent_jokes', [])
    print(f"DEBUG: Loading recent_jokes from session: {recent_jokes}")  # Debug log
    
    context = {
        'recent_jokes': json.dumps(recent_jokes),
    }
    return render(request, 'jokes.html', context)