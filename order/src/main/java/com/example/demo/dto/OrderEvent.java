package com.example.demo.dto;

import java.math.BigDecimal;

public record OrderEvent(
    String orderId,
    String productId,
    Integer quantity,
    BigDecimal amount

) {
}
