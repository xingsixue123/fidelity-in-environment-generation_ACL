module RefModule(input clk_in,rst,output reg clk_out);reg[3:0]period_count;reg[6:0]cycle_count;reg odd_period;wire[4:0]period=odd_period?9:8;wire[3:0]threshold=(period>>2)+1;
always @(posedge clk_in or negedge rst)if(!rst)begin clk_out<=0;period_count<=0;cycle_count<=0;odd_period<=0;end else begin clk_out<=period_count<=threshold;
 if(period_count==period-1)begin period_count<=0;if(cycle_count==23||cycle_count==86)odd_period<=~odd_period;if(cycle_count==86)cycle_count<=0;else cycle_count<=cycle_count+1;end else period_count<=period_count+1;end endmodule
