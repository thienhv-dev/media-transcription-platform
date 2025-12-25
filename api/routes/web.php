<?php

use Illuminate\Support\Facades\Route;

Route::get('/', function () {
    return view('welcome');
});

// Health check endpoint for Docker/Nginx
Route::get('/health', function () {
    return response('OK', 200)
        ->header('Content-Type', 'text/plain');
});
