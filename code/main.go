package main

import (
	"io"
	"log"
	"net/http"
)

// NewHandler returns the HTTP handler for the hello world endpoint.
func NewHandler() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		if r.Method != http.MethodGet {
			w.Header().Set("Allow", http.MethodGet)
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}

		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		io.WriteString(w, "hello world")
	})
}

func main() {
	log.Fatal(http.ListenAndServe(":8080", NewHandler()))
}
