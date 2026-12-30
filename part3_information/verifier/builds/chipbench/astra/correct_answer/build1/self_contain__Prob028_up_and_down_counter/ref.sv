// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input mode,
    output reg [3:0] number,
    output reg zero
);
always @(posedge clk or negedge rst_n)if(!rst_n)begin number<=0;zero<=0;end
 else begin zero<=(number==0);if(mode)number<=number==9?0:number+1'b1;else number<=number==0?9:number-1'b1;end
endmodule
