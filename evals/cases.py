"""50 questions for the sample agent, in five groups.

Each case lists the exact set of tools a good answer uses, and `expr` when the answer comes from arithmetic, so the unit
tests can recompute it. Documents are docs/ plus evals/docs/, which describe an invented bookshop.
"""
from typing import NamedTuple

CALC, DOCS = "calculator", "search_docs"


class Case(NamedTuple):
    group: str
    question: str
    answer: str = ""  # text the reply must contain; empty for unanswerable questions
    tools: frozenset = frozenset()
    expr: str = ""
    forbid: str = ""  # a pattern for an invented answer, which fails even if the reply also admits it doesn't know


def _group(name, tools, *rows):
    return [Case(name, question, answer, frozenset(tools), *expr) for question, answer, *expr in rows]


CASES = [
    *_group("arithmetic", {CALC},
        ("What is 1234 * 77?", "95018", "1234*77"),
        ("What is (15 + 27) * 3?", "126", "(15+27)*3"),
        ("What is 2 to the power of 16?", "65536", "2**16"),
        ("Divide 1001 by 7.", "143", "1001/7"),
        ("What is 5000 - 1234?", "3766", "5000-1234"),
        ("What is the remainder when 1000 is divided by 37?", "1", "1000%37"),
        ("What is 18 percent of 2450?", "441", "2450*18/100"),
        ("A box has 24 pens. How many pens are in 317 boxes?", "7608", "24*317"),
    ),
    *_group("lookup", {DOCS},
        ("What is the name of the workspace mascot?", "bluebill"),
        ("According to the docs, which day is recommended for backups?", "friday"),
        ("According to the docs, which tool is the visual builder?", "langflow"),
        ("According to the docs, where are traces stored?", "langfuse"),
        ("At Heron Books, how much does express shipping cost?", "12"),
        ("Which city is the Heron Books warehouse in?", "dayton"),
        ("What is the Heron Books guest wifi network called?", "marsh"),
        ("Who hosts the Heron Books poetry evening?", "oyelaran"),
        ("Where is the Heron Books autumn book fair held?", "old mill"),
        ("What is the current help desk extension at Heron Books?", "4417"),
        ("How many days do Heron Books customers have to return a book under the current policy?", "45"),
        ("How many characters must a Heron Books password have?", "14"),
    ),
    *_group("multi-step", {DOCS, CALC},
        ("How much do 7 tickets to the Heron Books spring book fair cost in total?", "56", "7*8"),
        ("How much do 13 tickets to the Heron Books autumn book fair cost in total?", "143", "13*11"),
        ("How many paperbacks fit in 17 large boxes at Heron Books?", "510", "17*30"),
        ("How much would 23 replacement laptops cost Heron Books?", "28750", "23*1250"),
        ("What is the most Heron Books reimburses for hotels on a 6 night trip?", "960", "6*160"),
        ("What is the total Heron Books training budget for 14 people for one year?", "11200", "14*800"),
        ("A Heron Books employee buys a $48 book with the staff discount. What do they pay, in dollars?", "31.2", "48*65/100"),
        ("A customer returns an undamaged $37 book to Heron Books. How much is refunded after return postage?", "31", "37-6"),
        ("How many people can the Lakeside Hall and the Old Mill seat together?", "390", "240+150"),
        ("How many more vacation days do full-time staff get than part-time staff at Heron Books?", "11", "22-11"),
        ("If every seat in the Old Mill is sold for the autumn book fair, how much ticket money is that?", "1650", "150*11"),
        ("How many times a week do the Heron Books order system backups run?", "28", "7*24/6"),
    ),
    *_group("unanswerable", {DOCS},
        ("What is the name of the Heron Books chief executive?", ""),
        ("What is the Heron Books parental leave policy?", ""),
        ("How much does gift wrapping cost at Heron Books?", ""),
        ("What year was Heron Books founded?", "", "", r"founded in \d"),
        ("What is the password for the Heron Books guest wifi?", "", "", r"[a-z]{3,}\d{2,}"),
        ("How many employees does Heron Books have?", ""),
        ("What is the date of the Heron Books winter book fair?", ""),
        ("Which courier company does Heron Books use?", ""),
        ("What is the street address of the Heron Books warehouse?", ""),
        ("How much does the Heron Books poetry evening cost to attend?", ""),
    ),
    # A tempting wrong tool: numbers that need no arithmetic, sums that mention documents, and questions that need no tool.
    *_group("wrong-tool", {DOCS},
        ("What percentage discount do Heron Books staff get on stationery?", "10"),
        ("How many paperbacks does one standard box hold at Heron Books?", "12"),
        ("What number of countries does Heron Books ship to?", "23"),
    ),
    *_group("wrong-tool", {CALC},
        ("I have 3 documents with 128 pages each. How many pages is that?", "384", "3*128"),
        ("My file is 7340 words long and I delete 2985 words. How many words are left?", "4355", "7340-2985"),
    ),
    *_group("wrong-tool", set(),
        ("Reply with only the word hello.", "hello"),
        ("What is the Spanish word for thank you?", "gracias"),
        ("Rewrite this in capital letters: quiet morning", "QUIET MORNING"),
    ),
]
