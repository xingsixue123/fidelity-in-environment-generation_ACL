module RefModule(clk,rst_n,read_en,write_en,read_addr,write_addr,write_data,read_data);
input wire clk;
input wire rst_n;
input wire read_en;
input wire write_en;
input wire [7:0] read_addr;
input wire [7:0] write_addr;
input wire [3:0] write_data;
output reg [3:0] read_data;
reg [3:0] mem[0:7];integer j;initial for(j=0;j<8;j=j+1)mem[j]=0;always @(posedge clk or negedge rst_n) if(!rst_n)read_data<=0;else if(read_en)read_data<=read_addr<8?mem[read_addr]:0;always @(posedge clk)if(rst_n&&write_en&&write_addr<8)mem[write_addr]<=write_data;
endmodule
