import secrets
import string

class PasswordGenerator:
    """A password generator of only 8 characters"""
    def __init__(self,length,upcase = True,lowcase = True,digits = True,symbol = True):
        self.length    = length
        self.uppercase = upcase
        self.lowercase = lowcase
        self.digits    = digits
        self.symbols   = symbol

        if self.length > 64:
            raise ValueError("Error, password must be of 8 characters. ")
        if self.uppercase == False and self.lowercase == False and self.digits == False and self.symbols == False :
            raise ValueError ("Error, password cant be empty. ")

    def _build_pool (self):
        """Private helper method to construct the character pool based on settings."""
        pool= ""

        if self.uppercase:
            pool += string.ascii_uppercase
        if self.lowercase:
            pool += string.ascii_lowercase
        if self.digits:
            pool += string.digits
        if self.symbols:
            pool += string.punctuation
        return pool

    def generate(self):
        pool = self._build_pool()
        password_chars = []

        # 1. Guarantee at least one of each selected type
        if self.uppercase:
            password_chars.append(secrets.choice(string.ascii_uppercase))
        if self.lowercase:
            password_chars.append(secrets.choice(string.ascii_lowercase))
        if self.digits:
            password_chars.append(secrets.choice(string.digits))
        if self.symbols:
            password_chars.append(secrets.choice(string.punctuation))

        # 2. Fill the remaining spots from the combined pool
        remaining = self.length - len(password_chars)
        for _ in range(remaining):
            password_chars.append(secrets.choice(pool))

        # 3. Cryptographically shuffle so guaranteed chars aren't always at the start
        secrets.SystemRandom().shuffle(password_chars)
        return "".join(password_chars)

if __name__ == "__main__":
    my_generator = PasswordGenerator(length=8)
    new_password = my_generator.generate()
    print(" Generated Password : ", new_password)

    




