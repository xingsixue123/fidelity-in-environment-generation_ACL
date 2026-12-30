`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] A,
    input wire [7:0] B,
    input wire vld_in,
    output logic [15:0] lcm_out,
    output logic [7:0] mcd_out,
    output logic vld_out
);
integer state;reg [7:0] x,y;reg [15:0] product;
wire [7:0] gcd=x|y;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin state<=0;x<=0;y<=0;product<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end
 else begin
  vld_out<=0;
  case(state)
   0:if(vld_in) begin x<=A;y<=B;product<=A*B;state<=1;end
   1:if(x==y||x==0||y==0)state<=2;else if(x>y)x<=x-y;else y<=y-x;
   2:begin mcd_out<=gcd;lcm_out<=(gcd==0)?0:product/gcd;vld_out<=1;state<=0;end
  endcase
 end
endmodule
