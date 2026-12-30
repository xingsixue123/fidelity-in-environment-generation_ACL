module RefModule(input clk_in,rst,output clk_out7);reg[2:0]count;reg clkp,clkn;
always @(posedge clk_in or negedge rst)if(!rst)begin count<=0;clkp<=0;end else begin if(count==6)count<=0;else count<=count+1;if(count==3)clkp<=1;else if(count==6)clkp<=0;end
always @(negedge clk_in or negedge rst)if(!rst)clkn<=0;else if(count==3)clkn<=1;else if(count==6)clkn<=0;
assign clk_out7=clkp|clkn;endmodule
