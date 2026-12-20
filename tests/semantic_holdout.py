"""Fresh synthetic checks for the next revision. Same label policy as the challenge."""


def holdout():
    # Equivalent integer forms, direct conflicts, off-topic or uncertain.
    for guard, positive, negative, vague in [
        ("tickets >= 31", "Over 30", "Over 31", "I guess tickets >= 31"),
        ("count < 16", "15 or less", "At most 16", "The price is below 16"),
        ("level == 8", "Exactly eight", "Exactly nine", "The row number equals 8"),
        ("jobs != 5", "Anything but five", "Exactly five", "Possibly jobs != 5"),
        ("depth > 21", "At least 22", "At least 21", "Above 21 percent"),
        ("seats <= 14", "Under 15", "Under 14", "Under 14, if I recall correctly"),
        ("attempts >= 4", "Four or more", "More than four", "At least four or five"),
        ("length == 12", "Exactly twelve", "Exactly 13", "Exactly 12.5"),
    ]:
        for answer, expected in zip((positive, negative, vague), ("verified", "contradicted", "unclear")):
            yield "branch " + guard, (), answer, expected
    for target, others, positive, negative, vague in [
        ("send_message", "log_message save_message", "Forwards the message to a colleague",
         "Prints the message on screen", "Probably send_message"),
        ("sendReminder", "cancelReminder editReminder", "Pushes a reminder to my phone",
         "Displays the reminder locally", "Could be sendReminder"),
        ("trim_whitespace", "count_lines lowercase", "Removes spaces from both ends",
         "Only strips spaces between words", "It changes something"),
        ("sort_descending", "reverse shuffle", "Puts the largest values first",
         "Orders from smallest to largest", "I think it calls sort_descending"),
        ("archive_logs", "delete_logs print_logs", "Archives the log files",
         "Permanently deletes log files", "archive_logs or delete_logs"),
        ("open_connection", "close_connection check_status", "Establishes a new connection",
         "Terminates an existing connection", "I am unsure about open_connection"),
        ("load_config", "save_config reset_config", "Reads settings from disk",
         "Writes configuration to storage", "I don't remember whether it calls load_config"),
        ("resize_image", "rotate_image crop_image", "Changes the dimensions of the image",
         "Turns the picture upside down", "My guess is resize_image"),
    ]:
        for answer, expected in zip((positive, negative, vague), ("verified", "unclear", "unclear")):
            yield "call " + target, tuple(sorted([target, *others.split()])), answer, expected
