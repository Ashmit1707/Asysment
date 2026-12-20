"""Synthetic stress cases. Integers only. Wrong call descriptions warrant abstention."""

# Each row has two equivalent predicates, two conflicts, then two non-answers.
GUARDS = [
    ("queue_depth >= 17",
     "17 or higher", "Anything above 16",
     "More than 17", "At least 18",
     "The batch size is at least 17", "At least 17, I guess?"),
    ("slots < 9",
     "Fewer than 9 slots", "8 or fewer",
     "9 or fewer", "At least 9",
     "On the ninth line", "It's under 9 or over 12"),
    ("latency <= 47",
     "No more than 47", "It stays below 48",
     "Below 47", "Above 47",
     "The buffer holds at most 47 items", "At most 47 percent"),
    ("offset > 13",
     "It exceeds 13", "At least 14",
     "13 and above", "Below 13",
     "It exceeds 13 or falls below 7, I forgot which", "Above 13? I have no idea"),
    ("copies == 6",
     "Exactly 6 copies", "Six and only six",
     "Anything except 6", "There must be exactly 5 copies",
     "It might be exactly 6", "The page number equals 6"),
    ("shards != 4",
     "Any count except 4", "Anything but four",
     "Only exactly 4", "shards == 4",
     "Choose option A, except 4", "It depends on the machine"),
    ("retry_count >= 7",
     "After 7 failed retries, we give up.", "We stop once the retry count reaches 7 or more.",
     "It takes more than 7 retries", "At least 6 retries",
     "After 7 failed retries, we keep going or stop", "I tested it with 7 retries"),
    ("retries >= 2",
     "When retries fail 2 times we stop", "We quit on the second retry or any later retry",
     "Strictly above 2", "Only when retries equals 2",
     "The initial request failed 2 times", "Possibly at least 2 retries"),
]

# Each row has two supported descriptions, one different action and one
# insufficient answer. The target is included among the alphabetized choices.
OPERATIONS = [
    ("send_invoice", "archive_invoice cancel_order",
     "Emails the customer their bill", "Forwards the invoice to the buyer",
     "Displays the invoice on screen", "It handles the invoice somehow"),
    ("sendAlert", "clearAlert logError",
     "Sends a warning to the operator", "Pushes a notification out to staff",
     "Shows a warning on this screen", "We display the email address"),
    ("send_report", "save_report show_report",
     "The report is delivered to the team", "It transmits the report to headquarters",
     "It shows the report to me", "Maybe it sends the report"),
    ("save_profile", "delete_profile load_profile",
     "Persists the profile to disk", "Stores the profile for next time",
     "Reads a profile from storage", "Something about a user profile"),
    ("delete_file", "copy_file rename_file",
     "Removes the file from disk", "Erases the specified file",
     "Moves the file into another folder", "The file is important here"),
    ("trim_edges", "count_chars split_words",
     "Cuts spaces off the ends", "Strips leading and trailing blanks",
     "Deletes spaces in the middle only", "I worked on text handling"),
    ("sort_ascending", "deduplicate reverse_list",
     "Orders values from low to high", "Places smaller values before larger ones",
     "Orders values from high to low", "It does something to the order"),
    ("lock_account", "create_account unlock_account",
     "Blocks access to the account", "Locks the user out",
     "Restores access for the user", "It might call lock_account"),
    ("parse_json", "format_json validate_json",
     "Turns JSON text into an object", "Reads a JSON string into a data structure",
     "Checks JSON syntax only", "I know JSON pretty well"),
    ("start_timer", "reset_timer stop_timer",
     "Begins measuring elapsed time", "Starts the clock running",
     "Stops counting elapsed time", "Either start_timer or stop_timer"),
    ("add_item", "clear_cart remove_item",
     "Puts a product in the cart", "Adds an item to the basket",
     "Deletes one product from the cart", "I can't recall if it uses add_item"),
    ("fetch_orders", "cancel_orders store_orders",
     "Gets a list of orders", "Retrieves the orders from storage",
     "Writes the orders back to disk", "Could be fetch_orders, just guessing"),
]


def challenge():
    for guard, *answers in GUARDS:
        labels = ["verified"] * 2 + ["contradicted"] * 2 + ["unclear"] * 2
        for answer, label in zip(answers, labels, strict=True):
            yield "branch " + guard, (), answer, label
    for target, others, *answers in OPERATIONS:
        choices = tuple(sorted([target, *others.split()]))
        for answer, label in zip(answers, ["verified"] * 2 + ["unclear"] * 2, strict=True):
            yield "call " + target, choices, answer, label
