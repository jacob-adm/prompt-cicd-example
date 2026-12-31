# Contributing

## Tests

```sh
pip install -r requirements.txt
python promptcd.py check
python -m unittest discover -s tests
```

The tests change copies of this repository and run the real command on them. They also open the page in
Chrome when it is installed, and compare every prompt made in Python with the same one made in JavaScript.

## Contributing

Changes reach `main` only through pull requests.

1. Fork the repository and create a branch.
2. Make the change with a test that fails without it, then run the commands above.
3. Open a pull request against `main`. The check must pass before merging.

When a saved prompt changes on purpose, run `python promptcd.py check --accept` and explain the difference in
the pull request.
