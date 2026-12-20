package com.example.orders.exception;

/**
 * A call to another service failed. Carries just enough context for one useful log line:
 * which dependency, for which product/customer, and what the upstream answered
 * ({@code upstreamStatus} is null when the call never got a response).
 */
public class DependencyFailureException extends RuntimeException {

	private final String dependency;

	private final String productId;

	private final Integer quantity;

	private final String customerId;

	private final Integer upstreamStatus;

	public DependencyFailureException(String dependency, String productId, Integer quantity,
			Integer upstreamStatus, String message, Throwable cause) {
		this(dependency, productId, quantity, null, upstreamStatus, message, cause);
	}

	private DependencyFailureException(String dependency, String productId, Integer quantity,
			String customerId, Integer upstreamStatus, String message, Throwable cause) {
		super(message, cause);
		this.dependency = dependency;
		this.productId = productId;
		this.quantity = quantity;
		this.customerId = customerId;
		this.upstreamStatus = upstreamStatus;
	}

	/** Same failure, tagged with the customer who placed the order. */
	public DependencyFailureException forCustomer(String customerId) {
		return new DependencyFailureException(dependency, productId, quantity, customerId,
				upstreamStatus, getMessage(), getCause());
	}

	public String getDependency() {
		return dependency;
	}

	public String getProductId() {
		return productId;
	}

	public Integer getQuantity() {
		return quantity;
	}

	public String getCustomerId() {
		return customerId;
	}

	public Integer getUpstreamStatus() {
		return upstreamStatus;
	}
}
