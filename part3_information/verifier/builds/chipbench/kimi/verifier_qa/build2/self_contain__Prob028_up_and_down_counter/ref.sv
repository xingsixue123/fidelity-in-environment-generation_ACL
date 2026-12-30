module RefModule(input clk,rst_n,mode,output reg[3:0]number,output reg zero);
always @(posedge clk or negedge rst_n)if(!rst_n)begin number<=0;zero<=0;end else begin zero<=number==0;if(mode)begin if(number==9)number<=0;else number<=number+1;end else begin if(number==0)number<=9;else number<=number-1;end end endmodule
