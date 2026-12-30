// Reference: 4x4 unsigned pipelined multiplier, latency exactly 2 clock edges.
// Stage 1 registers two partial sums of the shifted partial products, stage 2 registers their sum into mul_out.
// Async active-low reset clears everything.
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [7:0] sum_lo, sum_hi;

    wire [7:0] pp0 = mul_b[0] ? {4'd0, mul_a}        : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'd0, mul_a, 1'b0}  : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'd0, mul_a, 2'b00} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'd0, mul_a, 3'b000}: 8'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_lo  <= 8'd0;
            sum_hi  <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            sum_lo  <= pp0 + pp1;
            sum_hi  <= pp2 + pp3;
            mul_out <= sum_lo + sum_hi;
        end
    end
endmodule
