// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    output reg data
);
integer pos;localparam [5:0] pattern=6'b001011;always @(posedge clk or negedge rst_n)
 if(!rst_n)begin pos<=0;data<=0;end else begin data<=pattern[5-pos];pos<=(pos+1)%6;end
endmodule
