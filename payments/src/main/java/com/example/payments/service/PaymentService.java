package com.example.payments.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.payments.dto.CreatePaymentRequest;
import com.example.payments.dto.PaymentResponse;
import com.example.payments.exception.PaymentNotFoundException;
import com.example.payments.model.Payment;
import com.example.payments.repository.PaymentRepository;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

@Service
public class PaymentService {

	private static final Logger log = LoggerFactory.getLogger(PaymentService.class);

	private final PaymentRepository paymentRepository;

	private final MeterRegistry meterRegistry;

	private final DistributionSummary amountSummary;

	public PaymentService(PaymentRepository paymentRepository, MeterRegistry meterRegistry) {
		this.paymentRepository = paymentRepository;
		this.meterRegistry = meterRegistry;
		this.amountSummary = DistributionSummary.builder("payments.amount")
				.description("Amount of created payments")
				.register(meterRegistry);
	}

	@Transactional
	public PaymentResponse createPayment(CreatePaymentRequest request) {
		Payment saved = paymentRepository.save(
				new Payment(request.orderId(), request.amount(), request.method()));

		// Business metrics: count by method and track the amount distribution.
		Counter.builder("payments.created")
				.description("Payments created")
				.tag("method", saved.getMethod().name())
				.tag("status", saved.getStatus().name())
				.register(meterRegistry)
				.increment();
		amountSummary.record(saved.getAmount().doubleValue());

		log.atInfo()
				.addKeyValue("paymentId", saved.getId())
				.addKeyValue("status", saved.getStatus())
				.addKeyValue("orderId", saved.getOrderId())
				.addKeyValue("amount", saved.getAmount())
				.addKeyValue("method", saved.getMethod())
				.log("Payment created");

		return PaymentResponse.from(saved);
	}

	@Transactional(readOnly = true)
	public PaymentResponse getPayment(Long id) {
		log.atDebug().addKeyValue("paymentId", id).log("Looking up payment");
		return paymentRepository.findById(id)
				.map(PaymentResponse::from)
				.orElseThrow(() -> {
					log.atWarn().addKeyValue("paymentId", id).log("Payment not found");
					return new PaymentNotFoundException(id);
				});
	}
}
