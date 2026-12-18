SPENDORA password reset changes

1. Replace your existing app.py with Spendora_app_updated.py (rename it to app.py).
2. Copy templates/forgot_password.html and templates/reset_password.html into your existing templates folder.
3. In templates/auth.html, add this link near the login form:
   <a href="{{ url_for('forgot_password') }}">Forgot Password?</a>
4. Run: python app.py
5. Open http://127.0.0.1:5000/forgot-password
6. Submit the registered email. Copy the reset link from the terminal where Flask is running.
7. The link expires after 30 minutes.

This local demo prints reset links to the server terminal instead of emailing them.
Before deployment, configure email delivery and set a strong secret key through an environment variable.
