`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [15:0] data_out
);
reg [7:0] first;reg have;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin first<=0;have<=0;valid_out<=0;data_out<=0;end
 else begin
  valid_out<=0;
  if(valid_in) begin have<=~have;
   if(!have) first<=data_in;else begin valid_out<=1;data_out<={first,data_in};end
  end
 end
endmodule
