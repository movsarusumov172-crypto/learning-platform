from typing import Annotated, Literal

from pydantic import EmailStr, Field, SecretStr, field_validator, model_validator

from app.models import ContractModel
from app.models.learning import LearningPath

Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]
ExistingPassword = Annotated[SecretStr, Field(min_length=1, max_length=128)]
Code = Annotated[SecretStr, Field(min_length=6, max_length=6)]


class EmailAddress(ContractModel):
    email: EmailStr


class Name(ContractModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class Register(EmailAddress, Name):
    password: Password
    password_confirmation: Password

    @model_validator(mode="after")
    def matching_passwords(self) -> "Register":
        if self.password != self.password_confirmation:
            raise ValueError("Passwords must match")
        return self


class VerifyCode(EmailAddress):
    code: Code

    @field_validator("code")
    @classmethod
    def numeric_code(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if not raw.isascii() or not raw.isdigit():
            raise ValueError("Code must have six ASCII digits")
        return value


class Login(EmailAddress):
    password: ExistingPassword
    remember_me: bool = False


class NewPassword(ContractModel):
    new_password: Password
    password_confirmation: Password

    @model_validator(mode="after")
    def matching_passwords(self) -> "NewPassword":
        if self.new_password != self.password_confirmation:
            raise ValueError("Passwords must match")
        return self


class ResetPassword(VerifyCode, NewPassword):
    pass


class ChangePassword(NewPassword):
    current_password: ExistingPassword


class Account(EmailAddress, Name):
    pass


class Accepted(ContractModel):
    status: Literal["accepted"] = "accepted"


class CsrfToken(ContractModel):
    csrf_token: str


class AccountPaths(ContractModel):
    learning_paths: list[LearningPath]
