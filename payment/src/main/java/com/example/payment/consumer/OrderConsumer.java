package com.example.payment.consumer;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import com.example.payment.dto.CreatePaymentRequest;
import com.example.payment.dto.OrderEvent;
import com.example.payment.model.PaymentMethod;
import com.example.payment.service.PaymentService;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

@Component
public class OrderConsumer {

	private static final Logger log = LoggerFactory.getLogger(OrderConsumer.class);

	private final PaymentService paymentService;

	private final Counter processed;

	private final Counter failed;

	public OrderConsumer(PaymentService paymentService, MeterRegistry meterRegistry) {
		this.paymentService = paymentService;
		this.processed = Counter.builder("payments.order.events")
				.description("Order events consumed from Kafka")
				.tag("result", "success")
				.register(meterRegistry);
		this.failed = Counter.builder("payments.order.events")
				.description("Order events consumed from Kafka")
				.tag("result", "failure")
				.register(meterRegistry);
	}

	@KafkaListener(topics = "orders-topic", groupId = "payment-service")
	public void onOrderCreated(OrderEvent event) {
		log.atInfo()
				.addKeyValue("orderId", event.orderId())
				.addKeyValue("amount", event.amount())
				.log("Order event received");

		try {
			// The event carries no payment method yet, so default to CARD.
			paymentService.createPayment(new CreatePaymentRequest(
					Long.valueOf(event.orderId()),
					event.amount(),
					PaymentMethod.CARD));
			processed.increment();
		}
		catch (RuntimeException ex) {
			failed.increment();
			log.atError()
					.addKeyValue("orderId", event.orderId())
					.addKeyValue("amount", event.amount())
					.setCause(ex)
					.log("Failed to create payment for order event");
			throw ex; // let Kafka's error handler retry / log it
		}
	}
}
