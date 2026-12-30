module RefModule(clk,rst_n,A,B,vld_in,lcm_out,mcd_out,vld_out);
input wire clk;
input wire rst_n;
input wire [7:0] A;
input wire [7:0] B;
input wire vld_in;
output reg [15:0] lcm_out;
output reg [7:0] mcd_out;
output reg vld_out;
   reg [7:0] x,y,orig_a,orig_b; reg [1:0] state; always @(posedge clk or negedge rst_n) if(!rst_n) begin lcm_out<=0;mcd_out<=0;vld_out<=0;x<=0;y<=0;state<=0;orig_a<=0;orig_b<=0;end else begin vld_out<=0; case(state) 0:if(vld_in) begin x<=A;y<=B;orig_a<=A;orig_b<=B;state<=1;end 1:if(x==y || x==0 || y==0) state<=2; else if(x>y)x<=x-y; else y<=y-x; 2:begin mcd_out<=x==0?y:x; lcm_out<=(x==0&&y==0)?0:(orig_a*orig_b)/(x==0?y:x);vld_out<=1;state<=0;end endcase end
endmodule
