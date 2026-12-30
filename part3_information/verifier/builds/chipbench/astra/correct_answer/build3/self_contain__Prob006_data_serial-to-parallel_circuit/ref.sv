`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire valid_a,
 input wire data_a,
 output logic ready_a,
 output logic valid_b,
 output logic [6-1:0] data_b
);

reg [5:0] partial; integer used;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; used<=0; partial<=0; end
 else begin
  ready_a<=1; valid_b<=0;
  if(valid_a&&ready_a) begin
   partial[used]<=data_a;
   if(used==5) begin data_b<={data_a,partial[4:0]}; valid_b<=1; used<=0; end
   else used<=used+1;
  end
 end

endmodule
