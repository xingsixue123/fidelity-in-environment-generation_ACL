// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst,
    input d1,
    input d2,
    input sel,
    output reg out1,
    output reg out2,
    output reg out3
);
integer amount;wire [2:0] price=sel?5:3;
 always @* begin out1=rst&&!sel&&(amount>=price);out2=rst&&sel&&(amount>=price);out3=rst&&(amount>price);end
 always @(posedge clk or negedge rst)if(!rst)amount<=0;else if(amount>=price)amount<=0;
 else amount<=amount+(d1?1:(d2?2:0));
endmodule
