FROM nginx:alpine

# Копируем статические файлы (из корня проекта, т.к. context: .)
COPY frontend /usr/share/nginx/html

# Копируем конфиг (файл лежит в папке nginx)
COPY nginx/nginx.conf /etc/nginx/nginx.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
