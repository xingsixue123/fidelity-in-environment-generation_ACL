module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out
);
reg [151:0] reservoir;reg [151:0] joined;integer bits;
always @(posedge clk or negedge rst_n)
if(!rst_n) begin reservoir<=0;bits<=0;valid_out<=0;data_out<=0;end
else begin
valid_out<=0;
if(valid_in) begin
joined=(reservoir<<24)|data_in;
if(bits+24>=128) begin
data_out<=joined>>(bits+24-128);valid_out<=1;bits<=bits+24-128;
// Retain only the residual low bits for the next word.
reservoir<=joined & ((152'b1<<(bits+24-128))-1'b1);
end else begin reservoir<=joined;bits<=bits+24;end
end
end
endmodule
