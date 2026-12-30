// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk_in,
    input rst,
    output reg clk_out
);
integer period_pos,super_pos;integer length;
 always @* length=(super_pos<24)?8:9;
 always @(posedge clk_in or negedge rst)if(!rst)begin period_pos<=0;super_pos<=0;clk_out<=0;end
 else begin clk_out<=(period_pos<=3);period_pos<=period_pos==length-1?0:period_pos+1;super_pos<=(super_pos+1)%87;end
endmodule
