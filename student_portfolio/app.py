
import os
from io import BytesIO
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet




app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///portfolio.db'
app.config['SECRET_KEY'] = 'replace_with_your_secret_key'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}


os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'




class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False, unique=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

    course = db.Column(db.String(100))
    bio = db.Column(db.Text)
    is_admin = db.Column(db.Boolean, default=False)

    
    profile_image = db.Column(db.String(255))
    banner_image = db.Column(db.String(255))
    resume = db.Column(db.String(255))
    gmail = db.Column(db.String(255))
    skills = db.Column(db.Text)




class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    image_file = db.Column(db.String(255))
    date_posted = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    category = db.Column(db.String(80), nullable=True)
    





@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS




@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        existing = User.query.filter((User.email == email) | (User.username == username)).first()
        if existing:
            flash('User or email already exists.', 'danger')
            return redirect(url_for('register'))
        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, email=email, password=hashed)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pw = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password, pw):
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'danger')
    return redirect(url_for('home'))   


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out.', 'info')
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    projects = Project.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', projects=projects)





@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():

    projects = Project.query.filter_by(user_id=current_user.id).order_by(Project.date_posted.desc()).all()

    # Collect all unique categories for filter
    categories = sorted({p.category for p in projects if p.category})

    if request.method == 'POST':
        current_user.username = request.form['username']
        current_user.course = request.form['course']
        current_user.bio = request.form['bio']
        db.session.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('profile'))

    return render_template('profile.html', projects=projects, categories=categories)



from flask import flash

@app.route("/edit-profile", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":

        current_user.username = request.form.get("username")
        current_user.course = request.form.get("course")
        current_user.bio = request.form.get("bio")
        current_user.skills = request.form.get("skills")
        current_user.gmail = request.form.get("gmail")

        # Profile Picture
        pfp = request.files.get("profile_image")
        if pfp and pfp.filename:
            filename = secure_filename(pfp.filename)
            pfp.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            current_user.profile_image = filename

        # Banner Image
        banner = request.files.get("banner_image")
        if banner and banner.filename:
            filename2 = secure_filename(banner.filename)
            banner.save(os.path.join(app.config["UPLOAD_FOLDER"], filename2))
            current_user.banner_image = filename2

        # Resume PDF
        resume = request.files.get("resume_file")
        if resume and resume.filename:
            resume_name = secure_filename(resume.filename)
            resume.save(os.path.join(app.config["UPLOAD_FOLDER"], resume_name))
            current_user.resume = resume_name

        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))

    return render_template("edit_profile.html", user=current_user)







@app.route('/projects', methods=['GET', 'POST'])
@login_required
def projects():
    if request.method == 'POST':

        title = request.form['title']
        desc = request.form['description']
        category = request.form.get('category')  # <-- GET CATEGORY HERE

        file = request.files.get('image')
        filename = None

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        new_project = Project(
            title=title,
            description=desc,
            category=category,        # <-- SAVE CATEGORY HERE
            image_file=filename,
            user_id=current_user.id
        )

        db.session.add(new_project)
        db.session.commit()

        flash('Project added.', 'success')
        return redirect(url_for('projects'))

    projects = Project.query.filter_by(user_id=current_user.id).all()
    return render_template('projects.html', projects=projects)




@app.route('/projects/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_project(id):
    project = Project.query.get_or_404(id)

    if project.user_id != current_user.id and not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('projects'))

    if request.method == 'POST':
        project.title = request.form['title']
        project.description = request.form['description']
        project.category = request.form.get('category')   # <-- ADDED THIS

        # Handle image update
        file = request.files.get('image')
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            project.image_file = filename

        db.session.commit()
        flash('Project updated.', 'success')
        return redirect(url_for('projects'))

    return render_template('edit_project.html', project=project)


@app.route('/projects/delete/<int:id>')
@login_required
def delete_project(id):
    project = Project.query.get_or_404(id)
    if project.user_id != current_user.id and not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('projects'))
    db.session.delete(project)
    db.session.commit()
    flash('Project deleted.', 'info')
    return redirect(url_for('projects'))

@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('dashboard'))
    users = User.query.all()
    projects = Project.query.all()
    return render_template('admin_dashboard.html', users=users, projects=projects)

@app.route('/portfolio/<username>')
def public_portfolio(username):
    user = User.query.filter_by(username=username).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('home'))

    projects = Project.query.filter_by(user_id=user.id).all()

    # collect unique categories for filter dropdown
    categories = sorted({p.category for p in projects if p.category})

    return render_template(
        'public_portfolio.html',
        user=user,
        projects=projects,
        categories=categories
    )


@app.route('/download_portfolio/<username>')
def download_portfolio(username):
    user = User.query.filter_by(username=username).first()
    projects = Project.query.filter_by(user_id=user.id).all()
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = []
    elements.append(Paragraph(f"{user.username}'s Portfolio", styles['Title']))
    elements.append(Spacer(1, 12))
    for p in projects:
        elements.append(Paragraph(f"<b>{p.title}</b>", styles['Heading3']))
        elements.append(Paragraph(p.description or '', styles['Normal']))
        elements.append(Spacer(1, 12))
    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"{user.username}_portfolio.pdf")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/search")
def search():
    q = request.args.get("q", "")
    sort = request.args.get("sort", "recent")

    users = User.query

    
    if q:
        users = users.filter(User.username.ilike(f"%{q}%"))

    
    if sort == "recent":
        users = users.order_by(User.id.desc())
    elif sort == "oldest":
        users = users.order_by(User.id.asc())
    elif sort == "az":
        users = users.order_by(User.username.asc())
    elif sort == "za":
        users = users.order_by(User.username.desc())

    users = users.all()

    return render_template("search.html", users=users)


@app.route('/delete_account', methods=['POST'])
@login_required
def delete_account():
    user = current_user

    
    Project.query.filter_by(user_id=user.id).delete()

    
    db.session.delete(user)
    db.session.commit()

    logout_user()  
    flash("Your account has been deleted.", "info")
    return redirect(url_for('home'))



if __name__ == '__main__':
    app.run(debug=True)
