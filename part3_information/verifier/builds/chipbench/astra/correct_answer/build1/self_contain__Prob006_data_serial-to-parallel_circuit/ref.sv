// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input valid_a,
    input data_a,
    output reg ready_a,
    output reg valid_b,
    output reg [5:0] data_b
);
reg [5:0] partial;integer count;always @(posedge clk or negedge rst_n)
 if(!rst_n)begin ready_a<=0;valid_b<=0;data_b<=0;partial<=0;count<=0;end else begin ready_a<=1;valid_b<=0;
 if(valid_a&&ready_a)begin partial[count]<=data_a;if(count==5)begin data_b<={data_a,partial[4:0]};valid_b<=1;count<=0;end else count<=count+1;end end
endmodule
