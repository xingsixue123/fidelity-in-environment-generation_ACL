// Reference model: 4x4 unsigned pipelined multiplier, 2 register stages (stage 1 = partial sums, stage 2 = mul_out)
module RefModule (
    input        clk,
    input        rst_n,
    input  [3:0] mul_a,
    input  [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [7:0] sum_lo, sum_hi;      // stage 1: pp0+pp1 and pp2+pp3
    wire [7:0] p0 = mul_b[0] ? {4'b0, mul_a}        : 8'd0;
    wire [7:0] p1 = mul_b[1] ? {3'b0, mul_a, 1'b0}  : 8'd0;
    wire [7:0] p2 = mul_b[2] ? {2'b0, mul_a, 2'b0}  : 8'd0;
    wire [7:0] p3 = mul_b[3] ? {1'b0, mul_a, 3'b0}  : 8'd0;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_lo  <= 8'd0;
            sum_hi  <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            sum_lo  <= p0 + p1;
            sum_hi  <= p2 + p3;
            mul_out <= sum_lo + sum_hi;
        end
    end
endmodule
