package com.example.payment.consumer;

import java.time.Duration;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import com.example.payment.dto.CreatePaymentRequest;
import com.example.payment.dto.OrderEvent;
import com.example.payment.fault.FaultState;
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

	private final FaultState faultState;

	private final Duration slowProcessingDelay;

	public OrderConsumer(PaymentService paymentService, MeterRegistry meterRegistry, FaultState faultState,
			@Value("${payment.faults.slow-processing-delay:10s}") Duration slowProcessingDelay,
			@Value("${spring.kafka.consumer.max-poll-records:500}") int maxPollRecords,
			@Value("${spring.kafka.consumer.properties.max.poll.interval.ms:300000}") long maxPollIntervalMs) {
		this.paymentService = paymentService;
		this.faultState = faultState;
		this.slowProcessingDelay = slowProcessingDelay;
		if (!stallFitsPollInterval(slowProcessingDelay, maxPollRecords, maxPollIntervalMs)) {
			log.atWarn()
					.addKeyValue("slowProcessingDelayMs", slowProcessingDelay.toMillis())
					.addKeyValue("maxPollRecords", maxPollRecords)
					.addKeyValue("maxPollIntervalMs", maxPollIntervalMs)
					.log("slow-processing delay x max.poll.records exceeds max.poll.interval.ms: "
							+ "with the fault on and a full batch, Kafka will rebalance the group and redeliver "
							+ "the batch, which can create duplicate payments");
		}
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
		long startedAt = System.nanoTime();
		log.atInfo()
				.addKeyValue("orderId", event.orderId())
				.addKeyValue("amount", event.amount())
				.log("Order event received");

		// Fault injection: stall this listener thread. Search logs for fault=slow-processing.
		if (faultState.isEnabled(FaultState.SLOW_PROCESSING)) {
			stall(event);
		}

		try {
			// The event carries no payment method yet, so default to CARD.
			paymentService.createPayment(new CreatePaymentRequest(
					Long.valueOf(event.orderId()),
					event.amount(),
					PaymentMethod.CARD));
			processed.increment();
			log.atInfo()
					.addKeyValue("orderId", event.orderId())
					.addKeyValue("durationMs", elapsedMillis(startedAt))
					.log("Order event processed");
		}
		catch (RuntimeException ex) {
			failed.increment();
			log.atError()
					.addKeyValue("orderId", event.orderId())
					.addKeyValue("amount", event.amount())
					.addKeyValue("durationMs", elapsedMillis(startedAt))
					.setCause(ex)
					.log("Failed to create payment for order event");
			throw ex; // let Kafka's error handler retry / log it
		}
	}

	private static long elapsedMillis(long startedAtNanos) {
		return (System.nanoTime() - startedAtNanos) / 1_000_000;
	}

	/**
	 * The listener gets up to max.poll.records records per poll and handles them one at a time, so the
	 * time between two poll() calls can reach delay x records. It must stay below max.poll.interval.ms,
	 * otherwise Kafka declares this consumer dead, rebalances, and redelivers the whole batch.
	 */
	static boolean stallFitsPollInterval(Duration delay, int maxPollRecords, long maxPollIntervalMs) {
		return delay.toMillis() * (long) maxPollRecords < maxPollIntervalMs;
	}

	/**
	 * Simulates a slow consumer by sleeping on the listener thread. The thread stays busy and does not
	 * call poll() again, so lag builds up. See {@link #stallFitsPollInterval} for how long it may stall.
	 */
	private void stall(OrderEvent event) {
		log.atWarn()
				.addKeyValue("fault", FaultState.SLOW_PROCESSING)
				.addKeyValue("orderId", event.orderId())
				.addKeyValue("delayMs", slowProcessingDelay.toMillis())
				.log("INJECTED FAULT slow-processing: stalling order event for {} ms", slowProcessingDelay.toMillis());
		try {
			Thread.sleep(slowProcessingDelay);
		}
		catch (InterruptedException ex) {
			// Shutting down: stop waiting, keep the interrupt flag, and still process the message.
			Thread.currentThread().interrupt();
		}
	}
}
