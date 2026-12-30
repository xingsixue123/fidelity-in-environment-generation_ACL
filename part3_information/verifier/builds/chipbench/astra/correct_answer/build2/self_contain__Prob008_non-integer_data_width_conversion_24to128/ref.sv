`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out
);

reg [151:0] reservoir;
integer bits_used;
reg [151:0] appended;
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin reservoir<=0;bits_used<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in)begin
   appended=(reservoir<<24)|data_in;
   if(bits_used+24>=128)begin
    data_out<=appended>>(bits_used+24-128);valid_out<=1;
    bits_used<=bits_used+24-128;
   end else bits_used<=bits_used+24;
   reservoir<=appended;
  end
 end
end
endmodule
