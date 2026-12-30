module RefModule(clk,rst_n,read_en,write_en,read_addr,write_addr,write_data,read_data);
input clk;input rst_n;input read_en;input write_en;input [7:0] read_addr;input [7:0] write_addr;input [3:0] write_data;
output [3:0] read_data;
reg [3:0] mem [0:7]; reg [3:0] read_data; integer j; initial for(j=0;j<8;j=j+1) mem[j]=0; always @(posedge clk or negedge rst_n) if(!rst_n) read_data<=0; else if(read_en) read_data<=mem[read_addr[2:0]]; always @(posedge clk) if(rst_n && write_en) mem[write_addr[2:0]]<=write_data;
endmodule
