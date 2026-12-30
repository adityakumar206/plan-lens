"""Creates a key pair for the Snowflake service user and prints the SQL to register it."""
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

os.makedirs("keys", exist_ok=True)
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

with open("keys/snowflake_key.p8", "wb") as f:
    f.write(key.private_bytes(serialization.Encoding.PEM,
                              serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption()))

public_pem = key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo).decode()
public_body = "".join(line for line in public_pem.splitlines() if "-----" not in line)

print("Private key saved to keys/snowflake_key.p8 (never share or commit it).\n")
print("Run this in Snowflake:\n")
print(f"ALTER USER PLANLENS_SVC SET RSA_PUBLIC_KEY='{public_body}';")