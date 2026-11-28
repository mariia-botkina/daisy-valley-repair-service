FROM python:3.14-slim
WORKDIR /app
COPY app.py accounts.py index.html staff.html ui.css ui.js customer.js staff.js seed_demo.py translate_demo.py legacy_demo_translations.json ./
RUN useradd --uid 10001 --create-home student && mkdir /app/data && chown student:student /app/data
USER student
ENV DB_PATH=/app/data/tickets.db
EXPOSE 8080
CMD ["python", "-u", "app.py"]
