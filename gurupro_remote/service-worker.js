// service-worker.js

// [REVERTED] Gunakan SDK dari CDN global untuk pengembangan lokal.
importScripts('https://www.gstatic.com/firebasejs/10.7.1/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.7.1/firebase-firestore-compat.js');

// [REVERTED] Konfigurasi Firebase di-hardcode agar service worker bisa berfungsi secara mandiri.
const firebaseConfig = {
    apiKey: "AIzaSyDFtrP_bOa9AUIeJUuT48wSTNi7obErydI",
    authDomain: "gurupro-app-bc6cc.firebaseapp.com",
    projectId: "gurupro-app-bc6cc",
    storageBucket: "gurupro-app-bc6cc.firebasestorage.app",
    messagingSenderId: "375336548284",
    appId: "1:375336548284:web:056ac9219f7e955db3ddb9",
    measurementId: "G-DV56FN8CMX"
};

// Inisialisasi aplikasi Firebase di dalam service worker.
if (firebase.apps.length === 0) {
    firebase.initializeApp(firebaseConfig);
}

const CACHE_NAME = 'gurupro-pwa-cache-v1';
const URLS_TO_CACHE = [
    '/',
    '/index.html',
    './manifest.json',
    './logo.png',
    'https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap',
    'https://cdn.jsdelivr.net/npm/remixicon@3.5.0/fonts/remixicon.css'
];

// Install event: opens a cache and adds main assets to it.
self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then(cache => {
                console.log('[Service Worker] Pre-caching offline page');
                return cache.addAll(URLS_TO_CACHE);
            })
    );
    self.skipWaiting();
});

// Activate event: cleans up old caches.
self.addEventListener('activate', event => {
    const cacheWhitelist = [CACHE_NAME];
    event.waitUntil(
        caches.keys().then(cacheNames => {
            return Promise.all(
                cacheNames.map(cacheName => {
                    if (cacheWhitelist.indexOf(cacheName) === -1) {
                        return caches.delete(cacheName);
                    }
                })
            );
        })
    );
    return self.clients.claim();
});

// Fetch event: serves assets from cache first (cache-first strategy).
self.addEventListener('fetch', event => {
    // We only want to cache GET requests.
    if (event.request.method !== 'GET') {
        return;
    }

    event.respondWith(
        caches.open(CACHE_NAME).then(cache => {
            return cache.match(event.request)
                .then(response => {
                    // Return response from cache if found, otherwise fetch from network.
                    return response || fetch(event.request);
                });
        })
    );
});