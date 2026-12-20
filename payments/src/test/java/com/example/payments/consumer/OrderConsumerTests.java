package com.example.payments.consumer;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import org.junit.jupiter.api.Test;

class OrderConsumerTests {

	private static final long FIVE_MINUTES_MS = 300_000;

	@Test
	void defaultBatchSizeWithTenSecondStallIsUnsafe() {
		// 500 records x 10s = 5000s: 40 queued orders alone already take 400s.
		assertThat(OrderConsumer.stallFitsPollInterval(Duration.ofSeconds(10), 500, FIVE_MINUTES_MS)).isFalse();
	}

	@Test
	void cappedBatchStaysUnderPollInterval() {
		assertThat(OrderConsumer.stallFitsPollInterval(Duration.ofSeconds(10), 10, FIVE_MINUTES_MS)).isTrue();
	}

	@Test
	void boundaryIsExclusive() {
		// exactly equal to the interval is already too slow
		assertThat(OrderConsumer.stallFitsPollInterval(Duration.ofSeconds(30), 10, FIVE_MINUTES_MS)).isFalse();
		assertThat(OrderConsumer.stallFitsPollInterval(Duration.ofSeconds(29), 10, FIVE_MINUTES_MS)).isTrue();
	}
}
