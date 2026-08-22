# Architecture

3 docker containers:

```
browser --> frontend (nginx :8080)
                html/js

browser --> backend (fastapi :8000)
                |
                v
              postgres (volume pgdata)
```

js calls localhost:8000 directly.

when you click send, backend saves a row with status=pending. a loop every 5 sec looks for due rows and calls SenderFactory -> sender.send(). then status becomes sent or failed.

.env has provider names and db url. not baked into the image.
