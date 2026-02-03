from flask import Flask, render_template, request, jsonify
from model import (
    initialize_database,
    create_user,
    create_user_profile,
    update_user_profile,
    create_user_image,
    get_user_by_id,
    get_user_details_by_id,
    get_all_roles,
    get_users_with_pagination,
    delete_user_by_id,
    get_role_by_id,
    update_role,
    delete_role_by_id,
    
    auhthenticate_user
)
from config import Config, DevelopmentConfig, ProductionConfig
from flask_cors import CORS
import os, json
from extensions import db
from werkzeug.utils import secure_filename 
from model import create_role as create_role_model
from model import delete_role_by_id as delete_role_by_id_model
from flask_jwt_extended import JWTManager, jwt_required, get_jwt_identity
from auth import admin_required


# config_class='DevelopmentConfig' # for development
config_class = os.getenv("FLASK_CONFIG", "DevelopmentConfig")
app.config.from_object(f"config.{config_class}")
jwt = JWTManager()

app = Flask(__name__)
CORS(app)

# Ensure the upload folder exists 
#os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)
jwt.init_app(app)

with app.app_context():
    initialize_database()


# REGISTER OR CREATE A USER
@app.route("/register", methods=["POST"])
def register_user():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    email = data.get("email")
    role_name = data.get("role_name")

    try:
        user_id = create_user(username, password, email, role_name)
        return jsonify(
            {"message": "User created successfully", "user_id": user_id}
        ), 201
    except Exception as e:
        # Handle errors and conflicts, such as a duplicate username
        return jsonify(
            {"error": "User creation failed", "details": str(e)}
        ), 400

# Add a protected route
@app.route('/protected', methods=['GET'])
@jwt_required()
@admin_required
def protected_admin():
    current_user = get_jwt_identity()
    return jsonify(logged_in_as=current_user), 200

# CREATE A USER PROFILE WITH USER ID
@app.route("/user_profile/<int:user_id>", methods=["POST"])
def create_user_profile_by_id(user_id):
    data = request.get_json()
    profile_data = data.get("profile")

    try:
        user_id = create_user_profile(user_id, profile_data)
        return jsonify(
            {"message": "User created successfully", "profile_id": user_id}
        ), 201
    except Exception as e:
        # In a real application, you might log this error and return a more generic error message
        return jsonify(
            {"error": "Failed to create user", "details": str(e)}
        ), 400

#CREATE AN USER IMAGE WITH USER ID 
@app.route('/user_image', methods=['POST']) 
def create_user_image_by_id(): 
    if 'image' not in request.files: 
        return jsonify({"error": "No file part"}), 400 
    file = request.files['image']

    # If the user does not select a file, the browser submits an 
    # empty file without a filename. 
    if file.filename == '': 
        return jsonify({"error": "No selected file"}), 400 
    if file and allowed_file(file.filename): 
        filename = secure_filename(file.filename) 
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename) 
        file.save(filepath) 

        image_url = filepath 
        user_id = request.form.get('user_id') 
        image_name = request.form.get('image_name')  
    try: 
        # Call your model function to create the image with user_id 
        image_id = create_user_image(user_id, image_name, image_url) 
        return jsonify({"message": "User Image created successfully", "image_id": image_id}), 201 
    except Exception as e: 
        # In a real application, you might want to log this error and return a more generic error message 
        return jsonify({"error": "Failed to create image", "details": str(e)}), 400 

def allowed_file(filename): 
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'} 
    return '.' in filename and \
    filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS 
    
# CREATE ROLE
@app.route('/role', methods=['POST'])
def create_role():
    data = request.get_json()
    role_name = data.get('role_name')

    try:
        role_id = create_role_model(role_name)
        return jsonify({"message": "Role created successfully", "role_id": role_id}), 201
    except Exception as e:
        return jsonify({"error": "Role creation failed", "details": str(e)}), 400


# AUTHENTICATE USER
@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user_id = authenticate_user(username, password)
    if user_id:
        return jsonify({"message": "Login successful", "user_id": user_id}), 200
    else:
        return jsonify({"error": "Invalid credentials"}), 401

@app.route('/login-jwt', methods=['POST'])
def loginjwt():
    data = request.get_json()
    username = request.json.get('username', None)
    password = request.json.get('password', None)

    user_id = authenticate_user(username, password)
    if user_id:
        additional_claims = {"role": get_user_role(user_id)}
        access_token = create_access_token(identity=user_id, additional_claims=additional_claims)
        return jsonify({"access_token": access_token}), 200
    else:
        return jsonify({"error": "Invalid credentials"}), 401

@app.route('/users', methods=['GET'])
def list_users():
    data = request.get_json()

@app.route('/roles', methods=['GET'])
def list_roles():
    data = request.get_json()

    all_roles = get_all_roles()
    return jsonify({"rows": all_rows}), 200

# CHECK USER IS ADMIN FROM MODELS

per_page = data.get('per_page')
current_page = data.get('current_page')
offset = (current_page - 1) * per_page
users, total_count = get_users_with_pagination(per_page, offset)
total_pages = (total_count + per_page - 1) // per_page
# successful_msg = "Task ID" + str(task_id) + " is created successfully"
return jsonify({
    "users": users,
    "total_count": total_count,
    "total_pages": total_pages,
    "current_page": current_page
}), 200 


# READ ROLE BY ID
@app.route('/role/<int:role_id>', methods=['GET'])
def get_role_route(role_id):
    try:
        role = get_role_by_id(role_id)
    except Exception as e:
        return jsonify({"error": "Failed to retrieve role", "details": str(e)}), 400
    if role:
        return jsonify(role)
    else:
        return jsonify({"error": "Role not found"}), 404

#UPDATE ROLE BY ID
@app.route('/role/<int:role_id>', methods=['PUT'])
def update_role_route(role_id):
    data = request.get_json()
    role_name = data.get('role_name')
    try:
        result = update_role(role_id, role_name)
        if result:
            return jsonify({"message": "Role updated successfully"}), 201
        else:
            return jsonify({"error": "Role not found or update failed"}), 404
    except Exception as e:  
        return jsonify({"error": "Failed to update role", "details": str(e)}), 400

# DELETE ROLE BY ID
@app.route('/role/<int:role_id>', methods=['DELETE'])
def delete_role_route(role_id):
    try:
        result = delete_role_by_id(role_id)
        if result:
            return jsonify({"message": "Role deleted successfully"}), 200
        else:
            return jsonify({"error": "Role not found"}), 404
    except Exception as e:
        return jsonify({"error": "Failed to delete role", "details": str(e)}), 400

# GET USER WITH USER ID
@app.route("/user/<int:user_id>", methods=["GET"])
def user_by_id(user_id):
    user = get_user_by_id(user_id)
    if user:
        return jsonify(user)
    else:
        return jsonify({"error": "User not found"}), 404

# Get Role By ID
@app.route('/role/<int:role_id>', methods=['GET'])
def get_role_by_id_route(role_id):
    try:
    role = get_role_by_id(role_id)
    if role:
        return jsonify(role). 200
    else:
        return jsonify({"error": "Role not found"}), 404
    except Exception as e:
        return jsonify({"error": "Failed to get role", "details": str(e)}), 400

# GET USER DETAILS WITH USER ID
@app.route("/user_details/<int:user_id>", methods=["GET"])
def user_details_by_id(user_id):
    user = get_user_details_by_id(user_id)
    if user:
        return jsonify(user)
    else:
        return jsonify({"error": "User not found"}), 404

#Update USER WITH USER ID
@app.route('/user/<int:user_id>', methods=['PUT']) 
def update_user(user_id): 
    data = request.get_json() 
    user = update_user(user_id, data['username'], data['email'])
    if user: 
        return jsonify(user) 
    else: 
        return jsonify({"error": "User not found"}), 404


# UPDATE USER PROFILE WITH USER ID
@app.route("/user_profile/<int:user_id>", methods=["PUT"])
def update_user_details(user_id):
    data = request.get_json()
    profile_data = data.get("profile")

    user = update_user_profile(
        user_id,
        profile_data["first_name"],
        profile_data["last_name"],
        profile_data["contact_no"],
        profile_data["dob"],
        profile_data["bio"],
        profile_data["country"],
    )

    if user:
        return jsonify(user)
    else:
        return jsonify({"error": "User not found"}), 404

# UPDATE ROLE BY ID
@app.route('/role/<int:role_id>', methods=['PUT'])
def update_role_by_id_route(role_id):
    data = request.get_json()
    role_name = data.get('role_name')
    try: 
        result = update_role(role_id, role_name)
        if result:
            return jsonify({"message": "Role updated successfully"}), 200
        else:
            return jsonify({"error": "Role not found or update failed"}), 404
        except Exception as e:
            return jsonify({"error": "Failed to update role", "details": str(e)}), 400

# DELETE USER WITH USER ID
@app.route("/user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    user = delete_user_by_id(user_id)
    if user:
        return jsonify(
            {"message": f"User ID {user['user_id']} has been deleted successfully"}
        ), 201
    else:
        return jsonify({"error": "User not found"}), 404

# DELETE ROLE BY ID
@app.route('/role/<int:role_id>', methods=['DELETE'])
def delete_role_by_id_route(role_id):
    try:
        result = delete_role_by_id_model(role_id)
        if result:
            return jsonify({"message": "Role deleted successfully"}), 200
        else:
            return jsonify({"error": "Role not found or deletion failed"}), 404
    except Exception as e:
        return jsonify({"error": "Failed to delete role", "details": str(e)}), 400



if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1")
