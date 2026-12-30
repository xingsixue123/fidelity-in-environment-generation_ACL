module RefModule (input clk, input rst_n, input vld_in, input [7:0] A, input [7:0] B, output reg [15:0] lcm_out, output reg [7:0] mcd_out, output reg vld_out);

parameter DATA_W=8;
reg [DATA_W-1:0] x,y,orig_a,orig_b;
reg [2:0] phase;



always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin x<=0;y<=0;orig_a<=0;orig_b<=0;phase<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end
 else begin
  vld_out<=0;
  case(phase)
   0:if(vld_in) begin x<=A;y<=B;orig_a<=A;orig_b<=B;phase<=1;end
   1:if(x==0||y==0) phase<=2;
     else if(x==y) phase<=2;
     else if(x>y) x<=x-y;
     else y<=y-x;
   2:begin
     mcd_out<=x==0?y:x;
     lcm_out<=x==0&&y==0?0:((orig_a*orig_b)/(x==0?y:x));
     vld_out<=1;phase<=0;
   end
  endcase
 end
end
endmodule
