package com.example.payments.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.example.payments.model.Payment;

public interface PaymentRepository extends JpaRepository<Payment, Long> {
}
