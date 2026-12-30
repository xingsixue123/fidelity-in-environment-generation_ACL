// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    output reg [5:0] second,
    output reg [5:0] minute
);
always @(posedge clk or negedge rst_n)if(!rst_n)begin second<=0;minute<=0;end
 else if(minute<60)begin if(second==60)begin second<=1;minute<=minute+1'b1;end else second<=second+1'b1;end
endmodule
