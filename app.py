from flask import Flask, render_template, request, redirect, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import os, random, smtplib, datetime
import razorpay

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///data.db'
db = SQLAlchemy(app)

# ENV
EMAIL = os.getenv("EMAIL_USER")
PASSWORD = os.getenv("EMAIL_PASS")

RAZOR_KEY = os.getenv("RAZORPAY_KEY")
RAZOR_SECRET = os.getenv("RAZORPAY_SECRET")
PLAN_ID = os.getenv("RAZORPAY_PLAN")

razor = razorpay.Client(auth=(RAZOR_KEY, RAZOR_SECRET))

ADMIN_EMAIL = "sehraanil4@gmail.com"

# ================= MODELS =================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100))
    password = db.Column(db.String(200))
    role = db.Column(db.String(20), default="user")  # user / premium / ultra
    expiry = db.Column(db.DateTime)

class Series(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    img = db.Column(db.String(200))

class Episode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100))
    link = db.Column(db.String(300))
    series_id = db.Column(db.Integer)
    level = db.Column(db.String(20), default="free")  # free/premium/ultra

# ================= AUTH =================

@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        db.session.add(User(
            email=request.form['email'],
            password=generate_password_hash(request.form['password'])
        ))
        db.session.commit()
        return redirect('/login')
    return render_template("signup.html")

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        if user and check_password_hash(user.password, request.form['password']):

            otp = str(random.randint(100000,999999))
            session['otp'] = otp
            session['temp'] = user.email

            try:
                s = smtplib.SMTP('smtp.gmail.com',587)
                s.starttls()
                s.login(EMAIL, PASSWORD)
                s.sendmail(EMAIL, user.email, f"OTP: {otp}")
                s.quit()
            except:
                print("OTP:", otp)

            return redirect('/verify')

    return render_template("login.html")

@app.route('/verify', methods=['GET','POST'])
def verify():
    if request.method == 'POST':
        if request.form['otp'] == session.get('otp'):
            session['user'] = session['temp']
            return redirect('/')
    return render_template("verify.html")

# ================= HOME =================

@app.route('/')
def home():
    data = Series.query.all()
    return render_template("index.html", data=data)

@app.route('/series/<int:id>')
def series(id):
    eps = Episode.query.filter_by(series_id=id).all()
    return render_template("series.html", eps=eps)

@app.route('/watch/<int:id>')
def watch(id):
    if not session.get('user'):
        return redirect('/login')

    ep = Episode.query.get(id)
    user = User.query.filter_by(email=session['user']).first()

    # CHECK EXPIRY
    if user.expiry and user.expiry < datetime.datetime.now():
        user.role = "user"
        db.session.commit()

    if ep.level == "premium" and user.role not in ["premium","ultra"]:
        return redirect('/premium')

    if ep.level == "ultra" and user.role != "ultra":
        return redirect('/premium')

    return render_template("player.html", link=ep.link, level=ep.level)

# ================= PAYMENT =================

@app.route('/create_sub')
def create_sub():
    sub = razor.subscription.create({
        "plan_id": PLAN_ID,
        "customer_notify": 1,
        "total_count": 12
    })
    return jsonify(sub)

@app.route('/sub_success', methods=['POST'])
def sub_success():
    user = User.query.filter_by(email=session['user']).first()
    user.role = "premium"
    user.expiry = datetime.datetime.now() + datetime.timedelta(days=30)
    db.session.commit()
    return jsonify({"status":"ok"})

# ================= ADMIN =================

@app.route('/admin', methods=['GET','POST'])
def admin():
    if session.get('user') != ADMIN_EMAIL:
        return "Denied"

    if request.method == 'POST':

        if request.form.get("type") == "series":
            db.session.add(Series(
                title=request.form['title'],
                img=request.form['img']
            ))

        elif request.form.get("type") == "episode":
            db.session.add(Episode(
                title=request.form['title'],
                link=request.form['link'],
                series_id=request.form['series'],
                level=request.form['level']
            ))

        db.session.commit()

    return render_template("admin.html")

# ================= LOGOUT =================

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ================= RUN =================

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", port=10000)
