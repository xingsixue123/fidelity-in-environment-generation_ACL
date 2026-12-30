module RefModule #(parameter DATA_W=8)(input clk,rst_n,input[DATA_W-1:0]A,B,input vld_in,
 output reg[2*DATA_W-1:0]lcm_out,output reg[DATA_W-1:0]mcd_out,output reg vld_out);
reg[1:0]state;reg[DATA_W-1:0]a_work,b_work,a_original,b_original;
always @(posedge clk or negedge rst_n)if(!rst_n)begin state<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;a_work<=0;b_work<=0;a_original<=0;b_original<=0;end else begin vld_out<=0;case(state)
0:if(vld_in)begin a_work<=A;b_work<=B;a_original<=A;b_original<=B;state<=1;end
1:if(a_work==b_work)state<=2;else if(a_work>b_work)a_work<=a_work-b_work;else b_work<=b_work-a_work;
2:begin mcd_out<=a_work;lcm_out<=(a_original*b_original)/a_work;vld_out<=1;state<=0;end endcase end endmodule
