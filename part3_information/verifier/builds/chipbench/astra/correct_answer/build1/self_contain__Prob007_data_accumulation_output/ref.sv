// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input [7:0] data_in,
    input valid_a,
    input ready_b,
    output reg ready_a,
    output reg valid_b,
    output reg [9:0] data_out
);
integer count;always @* ready_a=!(valid_b&&!ready_b);
 always @(posedge clk or negedge rst_n)if(!rst_n)begin count<=0;valid_b<=0;data_out<=0;end
 else begin if(valid_b&&ready_b)valid_b<=0;if(valid_a&&ready_a)begin
 data_out<=(count==0?10'd0:data_out)+data_in;count<=(count+1)%4;if(count==3)valid_b<=1;end end
endmodule
