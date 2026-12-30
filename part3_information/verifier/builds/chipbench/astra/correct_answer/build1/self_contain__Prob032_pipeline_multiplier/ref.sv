// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input [3:0] mul_a,
    input [3:0] mul_b,
    output reg [7:0] mul_out
);
reg [7:0] stage;always @(posedge clk or negedge rst_n)if(!rst_n)begin stage<=0;mul_out<=0;end
 else begin stage<=mul_a*mul_b;mul_out<=stage;end
endmodule
