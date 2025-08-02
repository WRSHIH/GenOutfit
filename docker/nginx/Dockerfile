FROM nginx:alpine

COPY nginx-server.conf /etc/nginx/nginx.conf
COPY ssl/certificate.crt /etc/ssl/certs/certificate.crt
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80
EXPOSE 443

CMD ["nginx", "-g", "daemon off;"]