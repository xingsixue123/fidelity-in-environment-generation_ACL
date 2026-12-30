`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire [8-1:0] data_in,
 input wire valid_a,
 input wire ready_b,
 output logic ready_a,
 output logic valid_b,
 output logic [10-1:0] data_out
);

integer used;
always @* ready_a=!(valid_b&&!ready_b);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin used<=0; data_out<=0; valid_b<=0; end
 else begin
  if(valid_b&&ready_b) valid_b<=0;
  if(valid_a&&ready_a) begin
   data_out<=((used==0)?10'd0:data_out)+data_in;
   if(used==3) begin used<=0; valid_b<=1; end else used<=used+1;
  end
 end

endmodule
