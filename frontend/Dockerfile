FROM node:20-alpine AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund --registry=https://registry.npmmirror.com \
    && test -x node_modules/.bin/tsc

COPY . .
RUN npm run build

FROM nginx:1.27-alpine

ARG NGINX_CONF=nginx.conf

ENV BACKEND_HOST=backend \
    BACKEND_PORT=8001

COPY --from=build /app/dist /usr/share/nginx/html
COPY ${NGINX_CONF} /etc/nginx/templates/default.conf.template

EXPOSE 80 443
