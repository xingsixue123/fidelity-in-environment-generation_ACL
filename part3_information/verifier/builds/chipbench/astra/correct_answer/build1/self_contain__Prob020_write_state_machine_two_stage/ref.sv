// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst,
    input data,
    output reg flag
);
integer ones;always @* flag=rst && ones==4;always @(posedge clk or negedge rst)
 if(!rst)ones<=0;else if(ones==4)ones<=data?1:0;else if(data)ones<=ones+1;
endmodule
