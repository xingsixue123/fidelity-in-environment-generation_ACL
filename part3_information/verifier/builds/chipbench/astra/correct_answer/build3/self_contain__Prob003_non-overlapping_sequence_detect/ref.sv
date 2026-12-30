`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire data,
 output logic match,
 output logic not_match
);

reg [5:0] group_bits; integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin group_bits<=0; count<=0; match<=0; not_match<=0; end
 else begin
  group_bits<={group_bits[4:0],data};
  match<=0; not_match<=0;
  if(count==5) begin
   count<=0; match<=({group_bits[4:0],data}==6'b011100);
   not_match<=({group_bits[4:0],data}!=6'b011100);
  end else count<=count+1;
 end

endmodule
