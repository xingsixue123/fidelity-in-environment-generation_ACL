// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [4-1:0] mul_a,
    input wire [4-1:0] mul_b,
    output logic [8-1:0] mul_out
);
reg [7:0] pipe;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin pipe<=0; mul_out<=0; end
 else begin pipe<=mul_a*mul_b; mul_out<=pipe; end
endmodule
