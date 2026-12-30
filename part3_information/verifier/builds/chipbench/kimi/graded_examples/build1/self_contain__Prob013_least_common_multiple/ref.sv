module RefModule #(parameter DATA_W=8)(input clk,rst_n,input [DATA_W-1:0] A,B,input vld_in,
 output reg [2*DATA_W-1:0] lcm_out,output reg [DATA_W-1:0] mcd_out,output reg vld_out);
 localparam IDLE=0,RUN=1,FIN=2;reg [1:0] state;reg [DATA_W-1:0] ar,br;reg [2*DATA_W-1:0] product;
 wire [DATA_W-1:0] gcd=ar|br;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin state<=IDLE;ar<=0;br<=0;product<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end
  else begin vld_out<=0;case(state)
   IDLE:if(vld_in)begin ar<=A;br<=B;product<=A*B;state<=RUN;end
   RUN:begin if(ar==br||ar==0||br==0)state<=FIN;else if(ar>br)ar<=ar-br;else br<=br-ar;end
   FIN:begin mcd_out<=gcd;lcm_out<=(gcd==0)?0:product/gcd;vld_out<=1;state<=IDLE;end
   default:state<=IDLE;
  endcase end
 end
endmodule
