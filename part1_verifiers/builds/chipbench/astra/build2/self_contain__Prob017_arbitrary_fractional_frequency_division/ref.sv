`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk_in,
    input wire rst,
    output reg clk_out
);
integer period_count,cycle_count;reg odd;
always @(posedge clk_in or negedge rst)if(!rst)begin period_count<=0;cycle_count<=0;odd<=0;clk_out<=0;end
else begin
clk_out<=(period_count<=3);
if(period_count==((odd?9:8)-1))period_count<=0;else period_count<=period_count+1;
if(cycle_count==86)begin cycle_count<=0;odd<=!odd;end
else begin cycle_count<=cycle_count+1;if(cycle_count==23)odd<=!odd;end
end
endmodule
