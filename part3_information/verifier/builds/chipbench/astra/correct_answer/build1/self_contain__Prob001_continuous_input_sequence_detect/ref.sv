// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input a,
    output reg match
);
reg [7:0] history;always @(posedge clk or negedge rst_n)
 if(!rst_n)begin history<=0;match<=0;end else begin history<={history[6:0],a};match<=(history==8'h71);end
endmodule
