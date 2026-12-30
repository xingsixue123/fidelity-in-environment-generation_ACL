`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire valid_in,
 input wire [24-1:0] data_in,
 output logic valid_out,
 output logic [128-1:0] data_out
);

reg [151:0] buffer_bits;
integer used;
reg [151:0] merged;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin buffer_bits<=0; used<=0; valid_out<=0; data_out<=0; end
 else begin
  valid_out<=0;
  if(valid_in) begin
   merged=(buffer_bits<<24)|data_in;
   if(used+24>=128) begin
    data_out<=merged>>(used+24-128); valid_out<=1;
    used<=used+24-128;
   end else used<=used+24;
   buffer_bits<=merged;
  end
 end

endmodule
