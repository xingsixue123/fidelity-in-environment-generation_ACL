// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input read_en,
    input write_en,
    input [7:0] read_addr,
    input [7:0] write_addr,
    input [3:0] write_data,
    output reg [3:0] read_data
);
reg [3:0] mem[0:7];integer a;always @(posedge clk or negedge rst_n)
 if(!rst_n)begin read_data<=0;for(a=0;a<8;a=a+1)mem[a]<=0;end else begin
 if(write_en&&write_addr<8)mem[write_addr]<=write_data;
 if(read_en&&read_addr<8)read_data<=mem[read_addr];end
endmodule
