module RefModule(input wire clk,
input wire rst_n,
input wire read_en,
input wire write_en,
input wire [7:0] read_addr,
input wire [7:0] write_addr,
input wire [3:0] write_data,
output logic [3:0] read_data);
reg [3:0] mem[0:7];integer i;initial for(i=0;i<8;i=i+1) mem[i]=0;always @(posedge clk) if(write_en) mem[write_addr[2:0]]<=write_data;always @(posedge clk or negedge rst_n) if(!rst_n) read_data<=0;else if(read_en) read_data<=mem[read_addr[2:0]];
endmodule
