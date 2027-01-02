# Question test (F15.3)

Does a free model pick the right metric, filters and grouping from the
descriptions of `gold.listing_metrics`? The model (`gpt-oss-120b`) sees the
descriptions in the dbt model and one question at a time, and writes no SQL. It
also gets the city names and a short instruction on the reply format, which says
to filter only on what is asked and to group when the answer compares or ranks.
The app's question box has to send the same, or the score does not carry over.

Run it with `just question-test`. The questions and the right choices are in
`src/semantic/questions.yml`. It calls the model in the sandbox workspace, takes
about 6 minutes and about 53,000 tokens.

## Scores

| Run | Descriptions | Score |
| --- | --- | --- |
| First, 2027-01-02 | as released in F15.2 | 16 of 21 |
| Last, 2027-01-02 | improved, questions and grading unchanged | 20 of 21 |

What the first run got wrong, and what the descriptions now say:

- A filter on currency for a London price: a city has one currency.
- `accommodates = 4` for a group of four: a group of N needs `>= N`.
- `low_price_cad` for "cheapest areas": compare with `median_price_cad`.
- The rule "leave out areas under 20 listings" used as a filter: it is applied
  after grouping.

Still wrong in the last run: "Where in Sydney can I stay cheaply within 500 m of
a station?" gets `low_price_cad` instead of `median_price_cad`.

These 21 questions were used to improve the descriptions, so 20 of 21 is better
than new questions would score.

## Five new questions

The owner's questions, run once on 2027-01-02 with no changes after it: 5 of 5
(`src/semantic/new_questions.yml`). All five need something the data does not
have (travel time, landmarks, the host's language, subway lines, timetables), so
the right choice, set before the run, was "not available" each time.

So this shows that the model does not invent an answer. It does not show that it
picks the right metric for a new question: a model that always refused would
also score 5 of 5. It is also stricter than a user would want. The Montreal
question could still get prices for four guests by area, with a note that travel
time is unknown. The reply format has no way to say that yet.

## What counts as right

The metric, the filters and the grouping must match. These extras are allowed
because they do not change the number: `listing_count` beside any metric, a
price filter the metric already applies, and grouping by city when the answer is
about one city or ranks neighbourhoods (or by currency for the local price).
