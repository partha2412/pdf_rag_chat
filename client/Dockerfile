FROM node:20-alpine

WORKDIR /app

# Install dependencies
COPY package*.json ./
RUN npm install

# Copy frontend code
COPY . .

EXPOSE 5173

# --host 0.0.0.0 is required so Windows can access the container's Vite server
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
