FROM nginx:alpine
COPY index.html manifest.json icon-*.png /usr/share/nginx/html/
EXPOSE 80
