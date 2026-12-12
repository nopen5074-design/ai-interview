import argparse
import sqlite3

from werkzeug.security import generate_password_hash

from config import Config
from db import init_db


parser = argparse.ArgumentParser(description="Create or promote an administrator.")
parser.add_argument("email")
parser.add_argument("password")
parser.add_argument("--name", default="Administrator")
args = parser.parse_args()

init_db(Config.DATABASE)
connection = sqlite3.connect(Config.DATABASE)
user = connection.execute("SELECT user_id FROM users WHERE email=?", (args.email.lower(),)).fetchone()
if user:
    connection.execute("UPDATE users SET is_admin=1 WHERE user_id=?", (user[0],))
else:
    connection.execute(
        "INSERT INTO users(name,email,password_hash,is_admin) VALUES(?,?,?,1)",
        (args.name, args.email.lower(), generate_password_hash(args.password)),
    )
connection.commit()
connection.close()
print("Administrator account ready.")
