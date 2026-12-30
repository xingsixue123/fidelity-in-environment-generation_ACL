// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [23:0] data_in,
    output reg valid_out,
    output reg [127:0] data_out
);
reg [151:0] reservoir;reg [151:0] joined;integer bits;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin reservoir<=0;bits<=0;valid_out<=0;data_out<=0;end
 else begin valid_out<=0;if(valid_in)begin joined=(reservoir<<24)|data_in;
 if(bits+24>=128)begin data_out<=joined>>(bits+24-128);valid_out<=1;bits<=bits+24-128;end
 else bits<=bits+24;reservoir<=joined;end end
endmodule
