import bcrypt

# Hash a password using bcrypt
def get_password_hash(password):
    pwd_bytes = password.encode('utf8')
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(password=pwd_bytes, salt=salt)
    return hashed_password.decode('utf8')

# Check if the provided password matches the stored password (hashed)
def verify_password(plain_password, hashed_password):
    password_byte_enc = plain_password.encode('utf8')
    return bcrypt.checkpw(password = password_byte_enc , hashed_password = hashed_password.encode('utf8'))
