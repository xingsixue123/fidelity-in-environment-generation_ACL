// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk_in,
    input rst,
    output reg clk_out7
);
integer count;reg positive,negative;always @* clk_out7=positive|negative;
 always @(posedge clk_in or negedge rst)if(!rst)begin count<=0;positive<=0;end
 else begin count<=(count+1)%7;if(count==3)positive<=1;else if(count==6)positive<=0;end
 always @(negedge clk_in or negedge rst)if(!rst)negative<=0;else if(count==3)negative<=1;else if(count==6)negative<=0;
endmodule
