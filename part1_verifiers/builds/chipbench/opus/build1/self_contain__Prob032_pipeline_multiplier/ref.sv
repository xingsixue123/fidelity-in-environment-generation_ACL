// Reference: 4x4 unsigned pipelined multiplier, latency 2 (stage 1: partial sums, stage 2: mul_out).
// Asynchronous active-low reset clears both stages.
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    wire [7:0] t0 = mul_b[0] ? {4'd0, mul_a}      : 8'd0;
    wire [7:0] t1 = mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
    wire [7:0] t2 = mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
    wire [7:0] t3 = mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;
    reg  [7:0] s0, s1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            s0 <= 8'd0; s1 <= 8'd0; mul_out <= 8'd0;
        end else begin
            s0 <= t0 + t1;
            s1 <= t2 + t3;
            mul_out <= s0 + s1;
        end
    end
endmodule
