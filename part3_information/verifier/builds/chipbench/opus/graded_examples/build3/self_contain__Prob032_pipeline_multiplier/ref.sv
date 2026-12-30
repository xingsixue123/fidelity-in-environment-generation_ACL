`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    // Stage 1: two registered partial sums of the shifted partial products.
    // Stage 2: their sum registered into mul_out -> exactly 2-cycle latency.
    // Async active-low reset: mul_out = 0 at once and while rst_n is low.
    // The value produced by the FIRST rising edge after release is don't-care (X):
    // the prompt is ambiguous whether stage 1 must be cleared by reset ("reset the
    // multiplier to 0") or may hold operands applied before/during reset. From the
    // 2nd post-release edge on, mul_out = product of operands sampled one edge earlier.
    reg [7:0] ps_lo, ps_hi;
    reg       first;   // 1 until the first rising edge after reset release
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ps_lo   <= 8'd0;
            ps_hi   <= 8'd0;
            mul_out <= 8'd0;
            first   <= 1'b1;
        end else begin
            ps_lo   <= (mul_b[0] ? {4'd0, mul_a}       : 8'd0) + (mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0);
            ps_hi   <= (mul_b[2] ? {2'd0, mul_a, 2'd0} : 8'd0) + (mul_b[3] ? {1'b0, mul_a, 3'd0} : 8'd0);
            mul_out <= first ? 8'bxxxxxxxx : ps_lo + ps_hi;
            first   <= 1'b0;
        end
    end
endmodule
