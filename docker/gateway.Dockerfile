# Build stage
FROM golang:1.24-alpine AS builder

WORKDIR /app

COPY gateway/go.mod gateway/go.sum ./
RUN go mod download

COPY gateway/ ./
RUN CGO_ENABLED=0 GOOS=linux go build -o /gateway cmd/gateway/main.go

# Runtime stage
FROM alpine:3.21

RUN apk --no-cache add ca-certificates
RUN adduser -D -u 1000 gateway

COPY --from=builder /gateway /usr/local/bin/gateway
COPY gateway/policies/ /policies/

USER gateway

EXPOSE 8080

ENTRYPOINT ["gateway"]
