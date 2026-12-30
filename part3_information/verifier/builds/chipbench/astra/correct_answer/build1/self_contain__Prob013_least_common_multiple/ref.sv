// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input [7:0] A,
    input [7:0] B,
    input vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0] mcd_out,
    output reg vld_out
);
integer state;reg [7:0] x,y;reg [15:0] product;wire [7:0] gcd_value=x==0?y:x;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin state<=0;x<=0;y<=0;product<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end
 else begin vld_out<=0;case(state)
 0:if(vld_in)begin x<=A;y<=B;product<=A*B;state<=1;end
 1:if(x==y||x==0||y==0)state<=2;else if(x>y)x<=x-y;else y<=y-x;
 2:begin mcd_out<=gcd_value;lcm_out<=gcd_value==0?0:product/gcd_value;vld_out<=1;state<=0;end endcase end
endmodule
