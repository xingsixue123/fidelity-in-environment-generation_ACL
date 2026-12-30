module RefModule(input clk,rst_n,set,input[3:0]set_num,output reg zero,output reg[3:0]number);reg[3:0]num;
always @(posedge clk or negedge rst_n)if(!rst_n)begin num<=0;number<=0;zero<=0;end
else begin zero<=(num==0);number<=num;if(set)num<=set_num;else num<=num+1'b1;end endmodule
