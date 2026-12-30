// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk_fast,
    input clk_slow,
    input rst_n,
    input data_in,
    output reg data_out
);
reg toggle,sample,old_sample;always @(posedge clk_fast or negedge rst_n)if(!rst_n)toggle<=0;else if(data_in)toggle<=~toggle;
 always @(posedge clk_slow or negedge rst_n)if(!rst_n)begin sample<=0;old_sample<=0;data_out<=0;end
 else begin sample<=toggle;old_sample<=sample;data_out<=sample^old_sample;end
endmodule
