# Etapa 1: Node compila el front (TypeScript + React) a archivos estáticos.
FROM node:24-alpine AS compilar
WORKDIR /front
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Etapa 2: nginx sirve esos archivos. Node no queda en la imagen final.
FROM nginx:1.27-alpine
COPY --from=compilar /front/dist /usr/share/nginx/html
