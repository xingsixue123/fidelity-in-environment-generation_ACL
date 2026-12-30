// Reference model: 4x4 unsigned pipelined multiplier, exactly 2 register stages (latency 2 clock edges),
// active-low asynchronous reset clearing the whole pipeline (stage 1 and mul_out) to 0.
//   edge k   : stage1 <= a*b (inputs sampled at edge k), mul_out <= stage1(before edge k)
//   => mul_out after edge k+1 == product of the inputs sampled at edge k
module RefModule (
    input        clk,
    input        rst_n,
    input  [3:0] mul_a,
    input  [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [7:0] stage1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1  <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            stage1  <= {4'b0, mul_a} * {4'b0, mul_b};
            mul_out <= stage1;
        end
    end
endmodule
