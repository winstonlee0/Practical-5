from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from extensions import db, bcrypt
from sqlalchemy import text, exc
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
import datetime
db = SQLAlchemy()
bcrypt = Bcrypt()


def create_user_tables():
    user_table_sql = text(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(80) UNIQUE NOT NULL,
            password VARCHAR(64) NOT NULL,
            email VARCHAR(120) UNIQUE NOT NULL,
            status ENUM('0', '1', '2') DEFAULT '0', 
            modified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, 
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP 
        ) ENGINE=InnoDB;
        """
    )

    user_profile_table_sql = text(
        """
        CREATE TABLE IF NOT EXISTS user_profiles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            first_name VARCHAR(100) NULL,
            last_name VARCHAR(100) NULL,
            contact_no VARCHAR(15),
            dob DATE NULL,
            bio TEXT,
            country VARCHAR(100) NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        ) ENGINE=InnoDB;
        """
    )

    images_table_sql = text(
        """
        CREATE TABLE IF NOT EXISTS images (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            image_name VARCHAR(100) NOT NULL, 
            image_url VARCHAR(255) NOT NULL, 
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP 
        ) ENGINE=InnoDB;
        """
    )
    user_image_table_sql = text(""" 
    CREATE TABLE IF NOT EXISTS user_image ( 
        user_id INT NOT NULL, 
        image_id INT NOT NULL, 
        PRIMARY KEY (user_id, image_id), 
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE, 
        FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE 
    )ENGINE=InnoDB;  
""") 
    

    roles_table_sql = text("""
        CREATE TABLE IF NOT EXISTS roles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            role_name VARCHAR(50) UNIQUE NOT NULL
        ) ENGINE=InnoDB;
        """
    )
    user_role_table_sql = text("""
        CREATE TABLE IF NOT EXISTS user_role (
            user_id INT NOT NULL,
            role_id INT NOT NULL,
            PRIMARY KEY (user_id, role_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
        ) ENGINE=InnoDB;
        """)
    
    with db.engine.begin() as connection:
        connection.execute(user_table_sql)
        connection.execute(user_profile_table_sql)
        connection.execute(images_table_sql) 
        connection.execute(user_image_table_sql)  
        connection.execute(roles_table_sql)
        connection.execute(user_role_table_sql)
        


def initialize_database():
    """Create user tables if they don't exist before the first request."""
    create_user_tables()


# === CRUD USER ===
# CREATE USER
def create_user(username, password, email, role_name):
    try:
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8') # Hash the password
        print(hashed_password)
        # Insert into users table
        ## (i) CREATE user with SQL JOIN Statement
        user_sql = text(
            """
            INSERT INTO users (username, password, email)
            VALUES (:username, :password, :email);
            """
        )
        # Execute the query
        db.session.execute(
            user_sql,
            {"username": username, "password": hashed_password, "email": email})

        # Fetch the ID of the last inesrted row
        user_id = db.session.execute(text("SELECT LAST_INSERT_ID();")).fetchone()[0]

        get_role_id_sql = text("""
        SELECT id FROM roles WHERE role_name = :role_name;
        """)

        # Execute the query
        result = db.session.execute(get_role_id_sql, {"role_name": role_name})
        role = result.fetchone()
        role_id = role[0]

        print(role_id)

        # Insert user_id and role_id to "user_role" table
        assign_role_sql = text("""
        INSERT INTO user_role (user_id, role_id)
        VALUES (:user_id, :role_id);
        """)

        # Fetch the ID of the last inserted row
        db.session.execute(assign_role_sql, {"user_id": user_id, "role_id": role_id})

        # Fetch the last inserted user_id
        user_id = db.session.execute(
            text("SELECT LAST_INSERT_ID();")
        ).fetchone()[0]

        db.session.commit()
        return user_id

    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e

def authenticate_user_jwt(username, password):
    sql = text("""
    SELECT users.id as user_id, users.password as password, roles.name as role FROM users
    LEFT JOIN user_role ON users.id = user_role.user_id
    LEFT JOIN roles ON user_role.role_id = roles.id
    WHERE users.username = :username;
    """)
    result = db.session.execute(sql, {"username": username})
    user = result.mappings().first()  # This gives you a dict-like object
    if user:
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8') # Hash the password
        if bcrypt.check_password_hash(user['password'], password):
            # Create JWT token
            access_token = create_access_token(identity=str(user['user_id']),
            additional_claims={"role": user['role']},
            expires_delta=datetime.timedelta(minutes=15))
            return access_token # Return the JWT token
        else:
            return None # Authentication failed
    else:
        return None # Authentication failed

    if user and bcrypt.check_password_hash(user.password, password):
        return {
            "user_id": user.user_id,
            "role": user.role
        }
    else:
        return None

# CREATE ROLE
def create_role(role_name): 
    try: 
        # Insert into roles table 
        role_sql = text(""" 
        INSERT INTO roles (role_name) VALUES (:role_name) 
        """)
        db.session.execute(role_sql, {'role_name': role_name}) 
        role_id = db.session.execute(text('SELECT LAST_INSERT_ID();')).fetchone()[0]         
        db.session.commit() 
        return role_id 

    except Exception as e: 
        # Rollback the transaction in case of error 
        db.session.rollback() 
        raise e  
    

# CREATE USER PROFILE
def create_user_profile(user_id, profile_data):
    try:
        # Insert into user_profiles table
        profile_sql = text(
            """
            INSERT INTO user_profiles (user_id, first_name, last_name, contact_no, dob, bio, country)
            VALUES (:user_id, :first_name, :last_name, :contact_no, :dob, :bio, :country);
            """
        )
        user_profile_id = db.session.execute(
            text("SELECT LAST_INSERT_ID();")
        ).fetchone()[0]
        db.session.execute(profile_sql, {
            "user_id": user_id,
            "first_name": profile_data["first_name"],
            "last_name": profile_data["last_name"],
            "contact_no": profile_data["contact_no"],
            "dob": profile_data["dob"],
            "bio": profile_data["bio"],
            "country": profile_data["country"]
        })
        db.session.commit()
        return user_profile_id

    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e

# CREATE USER IMAGE 
def create_user_image(user_id, image_name, image_url): 
    try:
        image_sql = text(""" 
        INSERT INTO images (image_name, image_url)
        VALUES (:image_name, :image_url) 
        """) 

        # Execute the query 
        db.session.execute(image_sql, {'image_name': image_name, 'image_url':image_url}) 

        # Fetch the ID of the last inserted row 
        image_id = db.session.execute(text('SELECT LAST_INSERT_ID();')).fetchone()[0] 

        assign_image_sql = text(""" 
            INSERT INTO user_image (user_id, image_id) VALUES (:user_id, :image_id); 
            """) 
        db.session.execute(assign_image_sql, {'user_id': user_id, 'image_id': image_id}) 

        # user_image_id = db.session.execute(text('SELECT LAST_INSERT_ID();')).fetchone()[0]         
        db.session.commit() 
        return image_id 
    except Exception as e: 
        # Rollback the transaction in case of error 
        db.session.rollback() 
        raise e 

    
# GET USER BY ID
def get_user_by_id(user_id):
    try:
        sql = text("SELECT id, username, email FROM users WHERE id = :user_id")      
        result = db.session.execute(sql, {"user_id": user_id})
        user = result.fetchone()

        if user:
        # Convert the result into a dictionary if not None
            return user._asdict()
        else:
            return None

    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e

# ======================
# AUTHENTICATION
# ======================

def authenticate_user(username, password):
    # Hash the provided password
    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    sql = text
    ("SELECT id, username, password FROM users WHERE username = :username")
    result = db.session.execute(sql, {"username": username})
    user = result.mappings().first() # This gives you a dict-like object

# Check if user exists
if user:
    # compare hased password
    if bcrypt.check_password_hash(user['password'], password):
        return user['id'] # Authentication successful
    else:
        return None # Authentication failed
else:
    return None # Authentication failed

def get_users()
    sql = 'SELECT id, username, email FROM users'
    result = db.session.execute(sql)
    users =[dict(row) for row in result]
    return users

# GET/MODIFY USER PROFILE BY ID
def get_user_details_by_id(user_id):
    try:
        sql = text("""
SELECT
    users.id AS user_id,
    users.username,
    users.email,
    user_profiles.first_name,
    user_profiles.last_name,
    user_profiles.contact_no,
    user_profiles.dob,
    user_profiles.bio,
    user_profiles.country,
    r.role_name
FROM users
LEFT JOIN user_profiles 
    ON users.id = user_profiles.user_id
LEFT JOIN user_role ur 
    ON users.id = ur.user_id
LEFT JOIN roles r 
    ON ur.role_id = r.id
WHERE users.id = :user_id
""")


        result = db.session.execute(sql, {"user_id": user_id})
        user_details = result.fetchone()
        return user_details._asdict() if user_details else None

    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e

def get_user_details(per_page, offset):
    try:
        sql = text("""
        SELECT
                users.id AS user_id,
                users.username, 
                users.email,
                user_profiles.first_name,
                user_profiles.last_name,
                user_profiles.contact_no,
                user_profiles.dob,
                user_profiles.bio,
                user_profiles.country
        FROM users
        LEFT JOIN user_profiles ON users.id = user_profiles.user_id
        LIMIT :per_page OFFSET :offset;
        """)
        result = db.session.execute(sql, {"per_page": per_page, "offset": offset})
        return [dict(row) for row in result]
    except Exception as e:
        db.session.rollback()
        raise e

# GET ROLE BY ID
def get_role_by_id(role_id): 
    try: 
        sql = text("SELECT id, role_name FROM roles WHERE id = :role_id")       
        result = db.session.execute(sql, {"role_id": role_id}) 
        role = result.fetchone() 

        if role: 
        # Convert the result into a dictionary if not None 
            return role._asdict()
        else:
            return None

    except Exception as e: 
        # Rollback the transaction in case of error 
        db.session.rollback() 
        raise e

# GET ALL ROLES
def get_all_roles():
    try:
        sql = text("SELECT id, role_name FROM roles")
        result = db.session.execute(sql)
        roles = [{key: value for key, value in row.items()} for row in result.mappings()] 
        return roles 

        # Convert each role into a dictionary
        roles_list = [role._asdict() for role in roles]
        return roles_list

    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e
    
def get_user_by_id(user_id):
    try:
        sql = text("SELECT id, username, email FROM users WHERE id = :user_id")      
        result = db.session.execute(sql, {"user_id": user_id})
        user = result.fetchone()

        if user:
        # Convert the result into a dictionary if not None
            return user._asdict()
        else:
            return None
    except Exception as e:
        # Rollback the transaction in case of error
        db.session.rollback()
        raise e
    

#UPDATE USER ROLE
def update_role(role_id, role_name):
    sql = text("""
        UPDATE roles SET role_name=:role_name WHERE id=:role_id
    """)
    result = db.session.execute(sql, {"role_id": role_id, "role_name": role_name})
    db.session.commit()
    return {"role_id": role_id} if result.rowcount > 0 else None


# Delete ROLE By ID

def delete_role_by_id(role_id):
    try:
        sql = text("DELETE FROM roles WHERE id=:role_id")
        result = db.session.execute(sql, {"role_id": role_id})
        db.session.commit()
        return {"role_id": role_id} 
    except Exception as e:
        db.session.rollback()
        raise e


#UPDATE USER PROFILE 
def update_user_profile(user_id, first_name, last_name, contact_no, dob, bio, country): 
    try: 
        sql = text("""
        UPDATE user_profiles
        SET first_name=:first_name, last_name=:last_name, contact_no=:contact_no,
        dob=:dob, bio=:bio, country=:country
        WHERE user_id = :user_id;
        """)

        result = db.session.execute(sql, {'user_id': user_id, 'first_name': first_name, 'last_name':
last_name, 'contact_no': contact_no, 'dob': dob, 'bio': bio, 'country': country}) 
        db.session.commit() 
        print(result.rowcount) 
        if result.rowcount > 0: 
            # Convert the result into a dictionary if not None 
            return {"user_id": user_id} 
        else: 
            return None 

    except Exception as e: 
        # Rollback the transaction in case of error 
        db.session.rollback() 
        raise e 




#DELETE USER - UPDATE USER STATUS 
def delete_user_by_id(user_id):
    try:
        sql = text("""
            UPDATE users SET status = '2'
            WHERE id = :user_id
        """)
        result = db.session.execute(sql, {"user_id": user_id})
        db.session.commit()
        return {"user_id": user_id} if result.rowcount > 0 else None
    except Exception as e:
        db.session.rollback()
        raise e


# DELETE USER
def delete_user(user_id):
    """(vi) First remove user profile with the user_id, then remove user.

    Hint prompt:
    "Python with SQLAlchemy delete user with MySQL raw SQL statement
    and return deleted user_id"
    """
    pass


# create user with details
def create_user_with_details():
    pass

#create get user
def get_users(): 
    sql = 'SELECT id, username, email FROM users'
    result = db.session.execute(sql) 
    pass


