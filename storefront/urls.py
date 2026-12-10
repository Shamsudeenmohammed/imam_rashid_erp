from django.urls import path

from .views import (
    AboutView,
    AccountClaimOrderView,
    AccountHomeView,
    AccountLoginView,
    AccountLogoutView,
    AccountOrderDetailView,
    AccountOrderListView,
    AccountPasswordChangeView,
    AccountProfileView,
    AccountSignupView,
    AddToCartView,
    CartView,
    CheckoutView,
    ContactView,
    DemoPaymentView,
    HomeView,
    NewsletterSubscribeView,
    OrderDetailView,
    PaystackCallbackView,
    PaymentFailedView,
    PaymentInitializeView,
    PaymentView,
    ProductDetailView,
    RemoveCartView,
    ShopView,
    TrackOrderView,
    UpdateCartView,
    paystack_webhook,
)

app_name = "storefront"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("products/", ShopView.as_view(), name="shop"),
    path("products/<slug:slug>/", ProductDetailView.as_view(), name="product_detail"),
    path("about/", AboutView.as_view(), name="about"),
    path("contact/", ContactView.as_view(), name="contact"),
    path(
        "newsletter/subscribe/",
        NewsletterSubscribeView.as_view(),
        name="newsletter_subscribe",
    ),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/<int:product_id>/", AddToCartView.as_view(), name="cart_add"),
    path("cart/update/", UpdateCartView.as_view(), name="cart_update"),
    path("cart/remove/", RemoveCartView.as_view(), name="cart_remove"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path(
        "checkout/pay/<str:reference>/",
        PaymentView.as_view(),
        name="payment",
    ),
    path(
        "checkout/pay/<str:reference>/initialize/",
        PaymentInitializeView.as_view(),
        name="payment_initialize",
    ),
    path(
        "checkout/pay/<str:reference>/demo/",
        DemoPaymentView.as_view(),
        name="payment_demo",
    ),
    path(
        "payments/paystack/callback/",
        PaystackCallbackView.as_view(),
        name="paystack_callback",
    ),
    path(
        "payments/paystack/webhook/",
        paystack_webhook,
        name="paystack_webhook",
    ),
    path("orders/track/", TrackOrderView.as_view(), name="order_track"),
    # Customer accounts --------------------------------------------------
    path("account/signup/", AccountSignupView.as_view(), name="account_signup"),
    path("account/login/", AccountLoginView.as_view(), name="account_login"),
    path("account/logout/", AccountLogoutView.as_view(), name="account_logout"),
    path("account/", AccountHomeView.as_view(), name="account_home"),
    path("account/orders/", AccountOrderListView.as_view(), name="account_orders"),
    path(
        "account/orders/claim/",
        AccountClaimOrderView.as_view(),
        name="account_order_claim",
    ),
    path(
        "account/orders/<str:reference>/",
        AccountOrderDetailView.as_view(),
        name="account_order_detail",
    ),
    path("account/profile/", AccountProfileView.as_view(), name="account_profile"),
    path(
        "account/password/",
        AccountPasswordChangeView.as_view(),
        name="account_password_change",
    ),
    # Public order receipts / tracking -----------------------------------
    path(
        "orders/<str:reference>/",
        OrderDetailView.as_view(),
        name="order_detail",
    ),
    path(
        "orders/<str:reference>/failed/",
        PaymentFailedView.as_view(),
        name="payment_failed",
    ),
]
