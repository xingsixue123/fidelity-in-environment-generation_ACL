// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    output reg [3:0] gray_out
);
reg phase;reg [3:0] binary;wire [3:0] next_binary=binary+4'd1;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin phase<=0;binary<=0;gray_out<=0;end
 else begin phase<=!phase;if(phase)begin binary<=next_binary;gray_out<=next_binary^(next_binary>>1);end end
endmodule
