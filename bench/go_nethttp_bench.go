package main

import (
	"fmt"
	"net/http"
)

func main() {
	mux := http.NewServeMux()
	mux.HandleFunc("/ping", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"message":"pong"}`))
	})
	fmt.Println("go net/http bench listening on http://127.0.0.1:8081")
	if err := http.ListenAndServe("127.0.0.1:8081", mux); err != nil {
		panic(err)
	}
}
