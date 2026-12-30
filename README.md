
<p align="center">
	<img src="assets/openwishlist-banner.svg" alt="OpenWishlist - your private space for everything you want next" width="100%" />
</p>

<p align="center">
	<img src="frontend/public/openwishlist-icon.svg" alt="OpenWishlist icon" width="72" height="72" />
</p>

<h1 align="center">OpenWishlist</h1>

<p align="center">A private, self-hosted wishlist manager for collecting, organizing, and sharing the things you want next.</p>

[![Release](https://img.shields.io/github/v/release/Openwishlist/Openwishlist)](https://github.com/Openwishlist/Openwishlist/releases/latest) 
[![Build](https://github.com/Openwishlist/Openwishlist/actions/workflows/docker.yml/badge.svg)](https://github.com/Openwishlist/Openwishlist/actions/workflows/docker.yml) 
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-blue)](https://www.python.org/) 
[![Stars](https://img.shields.io/github/stars/Openwishlist/Openwishlist?style=social)](https://github.com/Openwishlist/Openwishlist/stargazers)
![GHCR Total downloads](https://ghcr-badge.elias.eu.org/shield/Openwishlist/Openwishlist/Openwishlist)



## Why OpenWishlist?

Keep wishlists close to home, without handing your plans to another platform. OpenWishlist is designed for a focused, low-friction experience that you can run on your own infrastructure.

## Features

- Create multiple lists and add products with a URL; OpenWishlist fetches product details.
- Search for products with SearXNG and review their current price and availability.
- Track price and availability changes, view price history, and receive in-app notifications.
- Mark items as acquired and keep your lists tidy.
- Use a responsive interface that works comfortably on desktop and mobile.
- Self-host your data with the included Docker setup.

## Getting Started

See the project documentation and [contribution guide](CONTRIBUTING.md) to run OpenWishlist locally or deploy it with Docker.

### Product search and tracking

Set `SEARXNG_INSTANCE_URL` to an instance reachable by the backend to enable product-name search. Product links can be added without this setting.

To check tracked products, schedule `python manage.py track_list_items` in the backend environment (for example, hourly with your host's scheduler). The command records price or availability changes and creates notifications for list members.

Administrators can enable notification event sources, set the VAPID contact, and generate Web Push keys under **Settings → Admin settings → Notifications**. Users choose their event preferences and enable push notifications for each browser under **Settings → User settings → Notification preferences**. Push delivery requires a secure origin (HTTPS, except localhost) and browser notification permission.

Administrators can also configure signed webhooks per list from the same notification settings section. Each webhook has independent event filters; its HMAC secret is shown only when created. Requests include the event name in `X-OpenWishlist-Event` and a SHA-256 HMAC in `X-OpenWishlist-Signature`.