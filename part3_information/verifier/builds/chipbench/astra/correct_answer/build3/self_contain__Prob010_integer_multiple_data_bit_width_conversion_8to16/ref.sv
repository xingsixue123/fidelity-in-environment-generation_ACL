`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire valid_in,
 input wire [8-1:0] data_in,
 output logic valid_out,
 output logic [16-1:0] data_out
);

reg [23:0] reservoir; integer used; reg [23:0] merged;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin reservoir<=0; used<=0; valid_out<=0; data_out<=0; end
 else begin
  valid_out<=0;
  if(valid_in) begin
   merged=(reservoir<<8)|data_in;
   reservoir<=merged;
   if(used+8>=16) begin data_out<=merged>>(used+8-16); valid_out<=1; used<=used+8-16; end
   else used<=used+8;
  end
 end

endmodule
