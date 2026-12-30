`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [7:0] A,
    input wire [7:0] B,
    input wire vld_in,
    output logic [15:0] lcm_out,
    output logic [7:0] mcd_out,
    output logic vld_out
);

integer phase;
reg [7:0] left,right;
reg [15:0] product;
wire [7:0] gcd_value=(left==0)?right:left;
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin phase<=0;left<=0;right<=0;product<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end
 else begin
  vld_out<=0;
  case(phase)
   0:if(vld_in)begin left<=A;right<=B;product<=A*B;phase<=1;end
   1:if(left==right || left==0 || right==0)phase<=2;
     else if(left>right)left<=left-right;else right<=right-left;
   2:begin mcd_out<=gcd_value;lcm_out<=gcd_value==0?0:product/gcd_value;vld_out<=1;phase<=0;end
  endcase
 end
end
endmodule
