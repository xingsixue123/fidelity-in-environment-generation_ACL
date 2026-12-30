// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input data,
    input data_valid,
    output reg match
);
integer prefix;always @* match=rst_n && prefix==4;
 always @(posedge clk or negedge rst_n) if(!rst_n)prefix<=0;else if(prefix==4)prefix<=data_valid&&!data?1:0;
 else if(data_valid)case(prefix)0:prefix<=data?0:1;1:prefix<=data?2:1;2:prefix<=data?3:1;3:prefix<=data?0:4;endcase
endmodule
