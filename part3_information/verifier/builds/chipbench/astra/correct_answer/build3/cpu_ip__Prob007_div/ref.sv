`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst,
 input wire signed_div_i,
 input wire [32-1:0] opdata1_i,
 input wire [32-1:0] opdata2_i,
 input wire start_i,
 input wire annul_i,
 output logic [64-1:0] result_o,
 output logic ready_o
);

integer remaining; reg busy;
reg [31:0] quotient,remainder;
reg [31:0] mag_a,mag_b;
reg [63:0] fixed_result;
always @(posedge clk)
 if(rst) begin busy<=0; remaining<=0; result_o<=0; ready_o<=0; quotient<=0; remainder<=0; fixed_result<=0; end
 else if(ready_o) begin if(!start_i || annul_i) begin ready_o<=0; result_o<=0; end end
 else if(busy) begin
  if(annul_i) begin busy<=0; result_o<=0; end
  else begin
   remaining<=remaining-1;
   if(remaining==2) fixed_result<={
    (signed_div_i&&opdata1_i[31])?(-remainder):remainder,
    (signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?(-quotient):quotient};
   if(remaining==1) begin busy<=0; if(start_i) begin ready_o<=1; result_o<=fixed_result; end end
  end
 end else if(start_i) begin
  mag_a=(signed_div_i&&opdata1_i[31])?-opdata1_i:opdata1_i;
  mag_b=(signed_div_i&&opdata2_i[31])?-opdata2_i:opdata2_i;
  busy<=1;
  if(opdata2_i==0) begin remaining<=2; quotient<=0; remainder<=0; fixed_result<=0; end
  else begin remaining<=34; quotient<=mag_a/mag_b; remainder<=mag_a%mag_b; end
 end

endmodule
