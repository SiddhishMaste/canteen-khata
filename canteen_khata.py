"""Canteen Khata Manager - OOP Lab project"""
import json
import os
from datetime import date

FILE = "khata.json"
MENU = {"1": ("Chai", 10), "2": ("Samosa", 15), "3": ("Poha", 25),
        "4": ("Maggi", 40), "5": ("Cold Coffee", 50)}


class Member:
    """Base class for anyone who has a khata (credit account)."""
    limit = 200
    discount = 0

    def __init__(self, mid, name, history=None):
        self.mid = mid
        self.name = name
        self.__history = history or []      # private: encapsulation

    @property
    def history(self):
        return list(self.__history)

    def balance(self):
        return sum(amount for _, _, amount in self.__history)

    def last_purchase(self):
        days = [day for day, _, amount in self.__history if amount > 0]
        return days[-1] if days else None

    def price_after_discount(self, price):
        return price - price * self.discount // 100

    def buy(self, item, price, qty):
        if qty <= 0:
            raise ValueError("Quantity must be more than 0")
        cost = self.price_after_discount(price) * qty
        if self.balance() + cost > self.limit:
            raise ValueError(f"Credit limit of Rs {self.limit} crossed")
        self.__history.append([str(date.today()), f"{item} x{qty}", cost])
        return cost

    def pay(self, amount):
        if amount <= 0 or amount > self.balance():
            raise ValueError("Enter an amount between 1 and the balance")
        self.__history.append([str(date.today()), "Payment", -amount])

    def to_dict(self):
        return {"type": type(self).__name__, "mid": self.mid,
                "name": self.name, "history": self.__history}


class Student(Member):          # inheritance
    limit = 500


class Faculty(Member):
    limit = 1500
    discount = 10               # changes price behaviour


class Canteen:
    """Holds all members and saves them to a file."""
    TYPES = {"Student": Student, "Faculty": Faculty}

    def __init__(self, path=FILE):
        self.path = path
        self.members = {}
        self.load()

    def load(self):
        if os.path.exists(self.path):
            with open(self.path) as f:
                for d in json.load(f):
                    cls = self.TYPES[d["type"]]
                    self.members[d["mid"]] = cls(d["mid"], d["name"], d["history"])

    def save(self):
        temp = self.path + ".tmp"       # write a copy first, then swap,
        with open(temp, "w") as f:      # so a power cut cannot spoil the file
            json.dump([m.to_dict() for m in self.members.values()], f, indent=2)
        os.replace(temp, self.path)

    def add(self, kind, mid, name):
        if not mid or not name:
            raise ValueError("ID and name cannot be empty")
        if mid in self.members:
            raise ValueError("This ID already exists")
        self.members[mid] = self.TYPES[kind](mid, name)

    def find(self, mid):
        if mid not in self.members:
            raise ValueError("Member not found")
        return self.members[mid]

    def defaulters(self):
        owing = [m for m in self.members.values() if m.balance() > 0]
        return sorted(owing, key=lambda m: m.balance(), reverse=True)


def remind(member):
    if member.balance() > 0:
        print(f"*** REMINDER: {member.name} owes Rs {member.balance()} "
              f"(last purchase {member.last_purchase()}) ***")
    else:
        print(f"{member.name} has no pending dues")


def register(canteen, mid):
    print("New customer")
    name = input("Name: ").strip()
    kind = "Faculty" if input("Faculty? (y/n): ").lower() == "y" else "Student"
    canteen.add(kind, mid, name)
    canteen.save()
    return canteen.find(mid)


def serve(canteen, member):
    while True:
        print("1.Take on khata  2.Pay  3.View khata  4.Next customer")
        choice = input("Choice: ").strip()
        try:
            if choice == "1":
                for key, (item, price) in MENU.items():
                    print(f"  {key}. {item:<12} Rs {price}")
                code = input("Item number: ").strip()
                if code not in MENU:
                    raise ValueError("No such item")
                cost = member.buy(*MENU[code], int(input("Quantity: ")))
                canteen.save()
                print(f"Added Rs {cost}. Total due: Rs {member.balance()}")
            elif choice == "2":
                member.pay(int(input("Amount: ")))
                canteen.save()
                print(f"Paid. Total due: Rs {member.balance()}")
            elif choice == "3":
                for day, what, amount in member.history:
                    print(f"  {day}  {what:<18} {amount:>5}")
                print(f"  Due: Rs {member.balance()} / Limit: Rs {member.limit}")
            elif choice == "4":
                return
            else:
                print("Invalid choice")
        except ValueError as error:
            print("Error:", error)


def main():
    canteen = Canteen()
    while True:                         # the counter stays open
        try:
            print("\n===== CANTEEN KHATA =====")
            mid = input("Customer ID (Enter = all dues): ").strip().upper()
            if not mid:
                for m in canteen.defaulters():
                    print(f"  {m.mid:<8} {m.name:<15} Rs {m.balance()}")
                if not canteen.defaulters():
                    print("No pending dues")
                continue
            if mid in canteen.members:
                member = canteen.find(mid)
                remind(member)
            else:
                member = register(canteen, mid)
            serve(canteen, member)
        except ValueError as error:
            print("Error:", error)
        except KeyboardInterrupt:
            print("\nStill running. Close the window to shut down.")
        except EOFError:
            break


if __name__ == "__main__":
    main()
