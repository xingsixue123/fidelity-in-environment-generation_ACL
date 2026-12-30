// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [7:0] data_in,
    output reg valid_out,
    output reg [11:0] data_out
);
reg [19:0] reservoir;reg [19:0] joined;integer bits;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin reservoir<=0;bits<=0;valid_out<=0;data_out<=0;end
 else begin valid_out<=0;if(valid_in)begin joined=(reservoir<<8)|data_in;
 if(bits+8>=12)begin data_out<=joined>>(bits+8-12);valid_out<=1;bits<=bits+8-12;end
 else bits<=bits+8;reservoir<=joined;end end
endmodule
