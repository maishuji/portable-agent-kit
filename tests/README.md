# Tests

Structural tests should verify metadata, unique names, referenced files, and adapter consistency. Behavioral tests belong under `evals/`.

Run the client-neutral installer tests with the Python standard library:

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
```

Installer tests use temporary source and destination directories; they do not
modify the user's installed skills or configure an agent client.
