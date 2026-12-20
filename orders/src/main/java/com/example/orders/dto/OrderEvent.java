package com.example.orders.dto;

import java.math.BigDecimal;

public record OrderEvent(
    String orderId,
    String productId,
    Integer quantity,
    BigDecimal amount

) {
}
