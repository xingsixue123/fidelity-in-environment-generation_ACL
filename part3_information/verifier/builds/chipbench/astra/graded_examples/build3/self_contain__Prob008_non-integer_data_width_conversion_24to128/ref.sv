`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [23:0] data_in,
    output logic valid_out,
    output logic [127:0] data_out
);
reg [151:0] bits_pending;integer count;
reg [151:0] combined;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin bits_pending<=0;count<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) begin
   combined=(bits_pending<<24)|data_in;
   if(count+24>=128) begin
    data_out<=combined>>(count+24-128);valid_out<=1;count<=count+24-128;
   end else count<=count+24;
   bits_pending<=combined;
  end
 end
endmodule
