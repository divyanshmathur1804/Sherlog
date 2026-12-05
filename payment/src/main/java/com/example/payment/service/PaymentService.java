package com.example.payment.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.payment.dto.CreatePaymentRequest;
import com.example.payment.dto.PaymentResponse;
import com.example.payment.exception.PaymentNotFoundException;
import com.example.payment.model.Payment;
import com.example.payment.repository.PaymentRepository;

@Service
public class PaymentService {

	private static final Logger log = LoggerFactory.getLogger(PaymentService.class);

	private final PaymentRepository paymentRepository;

	public PaymentService(PaymentRepository paymentRepository) {
		this.paymentRepository = paymentRepository;
	}

	@Transactional
	public PaymentResponse createPayment(CreatePaymentRequest request) {
		Payment saved = paymentRepository.save(
				new Payment(request.orderId(), request.amount(), request.method()));

		log.atInfo()
				.addKeyValue("paymentId", saved.getId())
				.addKeyValue("orderId", saved.getOrderId())
				.addKeyValue("amount", saved.getAmount())
				.addKeyValue("method", saved.getMethod())
				.log("Payment created");

		return PaymentResponse.from(saved);
	}

	@Transactional(readOnly = true)
	public PaymentResponse getPayment(Long id) {
		return paymentRepository.findById(id)
				.map(PaymentResponse::from)
				.orElseThrow(() -> new PaymentNotFoundException(id));
	}
}
