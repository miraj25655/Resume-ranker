
from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route('/')
def hello():
    return jsonify({"status": "ok", "message": "Minimal server is running"})

if __name__ == '__main__':
    print("Starting minimal server on 5000...")
    app.run(port=5000)
